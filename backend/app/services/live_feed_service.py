import asyncio
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
import logging
from typing import Any, Dict, List
import xml.etree.ElementTree as ET

import httpx

from app.core.market_hours import get_market_session_status
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json,text/html,application/xml,*/*",
}


def _nse_item(sym: str, name: str, display: str | None = None) -> Dict[str, str]:
    clean = sym.replace(".NS", "").replace(".BO", "").upper()
    return {
        "symbol": sym if "." in sym else f"{clean}.NS",
        "display": display or clean,
        "name": name,
        "currency": "INR",
        "nse_symbol": clean if not sym.endswith(".BO") else "",
    }


YAHOO_BUNDLES: Dict[str, List[Dict[str, str]]] = {
    "stocks": [
        _nse_item("RELIANCE.NS", "Reliance Industries Ltd"),
        _nse_item("TCS.NS", "Tata Consultancy Services Ltd"),
        _nse_item("HDFCBANK.NS", "HDFC Bank Ltd"),
        _nse_item("TMPV.NS", "Tata Motors Passenger Vehicles Ltd"),
        _nse_item("INFY.NS", "Infosys Ltd"),
        _nse_item("ICICIBANK.NS", "ICICI Bank Ltd"),
        _nse_item("SBIN.NS", "State Bank of India"),
        _nse_item("IRFC.NS", "Indian Railway Finance Corp Ltd"),
        _nse_item("SUZLON.NS", "Suzlon Energy Ltd"),
        _nse_item("ETERNAL.NS", "Eternal Ltd (formerly Zomato)"),
    ],
    "indices": [
        {"symbol": "^NSEI", "display": "NIFTY 50", "name": "NSE NIFTY 50 Benchmark", "currency": "INR", "nse_symbol": "NIFTY50", "filter_id": "nifty_50"},
        {"symbol": "^NSEBANK", "display": "NIFTY BANK", "name": "NSE NIFTY Bank Index", "currency": "INR", "nse_symbol": "BANKNIFTY", "filter_id": "nifty_bank"},
        {"symbol": "NIFTY_MIDCAP_100.NS", "display": "NIFTY MIDCAP 100", "name": "NSE NIFTY Midcap 100", "currency": "INR", "filter_id": "nifty_midcap_100"},
        {"symbol": "^BSESN", "display": "BSE SENSEX", "name": "S&P BSE SENSEX", "currency": "INR", "nse_symbol": "SENSEX", "filter_id": "sensex"},
        {"symbol": "SMLSEL.BO", "display": "BSE SMALLCAP", "name": "S&P BSE SmallCap Select", "currency": "INR", "filter_id": "bse_smallcap"},
        {"symbol": "^INDIAVIX", "display": "INDIA VIX", "name": "NSE Volatility Index", "currency": "PTS", "filter_id": "india_vix"},
        {"symbol": "BSE-100.BO", "display": "BSE 100", "name": "S&P BSE 100 Index", "currency": "INR", "filter_id": "bse_100"},
        {"symbol": "BSE-200.BO", "display": "BSE 200", "name": "S&P BSE 200 Index", "currency": "INR", "filter_id": "bse_200"},
        {"symbol": "^CNX100", "display": "NIFTY 100", "name": "NSE NIFTY 100 Broad Benchmark", "currency": "INR", "filter_id": "nifty_100"},
    ],
    "fno": [
        {"symbol": "^NSEI", "display": "NIFTY SPOT", "name": "NIFTY 50 Underlying (Lot: 75)", "currency": "INR", "nse_symbol": "NIFTY50"},
        {"symbol": "^NSEBANK", "display": "BANKNIFTY SPOT", "name": "NIFTY Bank Underlying (Lot: 30)", "currency": "INR", "nse_symbol": "BANKNIFTY"},
        {"symbol": "^INDIAVIX", "display": "INDIA VIX", "name": "Implied Volatility Benchmark", "currency": "PTS"},
        _nse_item("RELIANCE.NS", "Reliance Industries F&O Underlying", "RELIANCE F&O"),
        _nse_item("HDFCBANK.NS", "HDFC Bank F&O Underlying", "HDFCBANK F&O"),
        _nse_item("SBIN.NS", "State Bank of India F&O Underlying", "SBIN F&O"),
        _nse_item("INFY.NS", "Infosys F&O Underlying", "INFY F&O"),
    ],
    "etf": [
        _nse_item("NIFTYBEES.NS", "Nippon India ETF Nifty 50 BeES"),
        _nse_item("BANKBEES.NS", "Nippon India ETF Nifty Bank BeES"),
        _nse_item("JUNIORBEES.NS", "Nippon India ETF Nifty Next 50 Junior BeES"),
        _nse_item("GOLDBEES.NS", "Nippon India ETF Gold BeES"),
        _nse_item("SILVERBEES.NS", "Nippon India Silver ETF"),
        _nse_item("ITBEES.NS", "Nippon India ETF Nifty IT"),
        _nse_item("LIQUIDBEES.NS", "Nippon India ETF Liquid BeES"),
        _nse_item("CPSEETF.NS", "Nippon India CPSE ETF"),
    ],
    "commodities": [
        _nse_item("GOLDBEES.NS", "Nippon India Gold BeES (NSE)", "GOLD ETF (INR)"),
        _nse_item("SILVERBEES.NS", "Nippon India Silver ETF (NSE)", "SILVER ETF (INR)"),
        {"symbol": "GC=F", "display": "GOLD FUTURES", "name": "COMEX Gold Futures ($/oz)", "currency": "USD"},
        {"symbol": "SI=F", "display": "SILVER FUTURES", "name": "COMEX Silver Futures ($/oz)", "currency": "USD"},
        {"symbol": "CL=F", "display": "CRUDE OIL WTI", "name": "NYMEX Light Sweet Crude ($/bbl)", "currency": "USD"},
        {"symbol": "NG=F", "display": "NATURAL GAS", "name": "Henry Hub Natural Gas ($/MMBtu)", "currency": "USD"},
        {"symbol": "HG=F", "display": "COPPER FUTURES", "name": "COMEX High Grade Copper ($/lb)", "currency": "USD"},
    ],
    "metals": [
        _nse_item("GOLDBEES.NS", "Nippon India Gold BeES (NSE)", "GOLD ETF (INR)"),
        _nse_item("SILVERBEES.NS", "Nippon India Silver ETF (NSE)", "SILVER ETF (INR)"),
        {"symbol": "GC=F", "display": "GOLD (COMEX)", "name": "Gold Futures ($/oz)", "currency": "USD"},
        {"symbol": "SI=F", "display": "SILVER (COMEX)", "name": "Silver Futures ($/oz)", "currency": "USD"},
        {"symbol": "HG=F", "display": "COPPER (COMEX)", "name": "Copper Futures ($/lb)", "currency": "USD"},
        {"symbol": "PL=F", "display": "PLATINUM", "name": "NYMEX Platinum Futures ($/oz)", "currency": "USD"},
        _nse_item("TATASTEEL.NS", "Tata Steel Ltd (NSE Metals)", "TATA STEEL"),
    ],
    "us_stocks": [
        {"symbol": "AAPL", "display": "AAPL", "name": "Apple Inc. (NASDAQ)", "currency": "USD"},
        {"symbol": "NVDA", "display": "NVDA", "name": "NVIDIA Corporation (NASDAQ)", "currency": "USD"},
        {"symbol": "MSFT", "display": "MSFT", "name": "Microsoft Corporation (NASDAQ)", "currency": "USD"},
        {"symbol": "GOOGL", "display": "GOOGL", "name": "Alphabet Inc. (NASDAQ)", "currency": "USD"},
        {"symbol": "AMZN", "display": "AMZN", "name": "Amazon.com Inc. (NASDAQ)", "currency": "USD"},
        {"symbol": "META", "display": "META", "name": "Meta Platforms Inc. (NASDAQ)", "currency": "USD"},
        {"symbol": "TSLA", "display": "TSLA", "name": "Tesla Inc. (NASDAQ)", "currency": "USD"},
    ],
}

# Live-evaluated stock screener baskets triggered from the cascading "Stocks >" mega-menu
STOCK_SCREENER_GROUPS: Dict[str, Dict[str, Any]] = {
    "large_cap": {
        "title": "Large Cap Stocks (NSE Live)",
        "items": [
            _nse_item("RELIANCE.NS", "Reliance Industries Ltd"),
            _nse_item("TCS.NS", "Tata Consultancy Services Ltd"),
            _nse_item("HDFCBANK.NS", "HDFC Bank Ltd"),
            _nse_item("BHARTIARTL.NS", "Bharti Airtel Ltd"),
            _nse_item("ICICIBANK.NS", "ICICI Bank Ltd"),
            _nse_item("INFY.NS", "Infosys Ltd"),
            _nse_item("SBIN.NS", "State Bank of India"),
            _nse_item("LT.NS", "Larsen & Toubro Ltd"),
        ],
    },
    "mid_cap": {
        "title": "Mid Cap Stocks (NSE Live)",
        "items": [
            _nse_item("PERSISTENT.NS", "Persistent Systems Ltd"),
            _nse_item("COFORGE.NS", "Coforge Ltd"),
            _nse_item("DIXON.NS", "Dixon Technologies (India) Ltd"),
            _nse_item("TRENT.NS", "Trent Ltd"),
            _nse_item("BHEL.NS", "Bharat Heavy Electricals Ltd"),
            _nse_item("VOLTAS.NS", "Voltas Ltd"),
            _nse_item("CUMMINSIND.NS", "Cummins India Ltd"),
            _nse_item("POLYCAB.NS", "Polycab India Ltd"),
        ],
    },
    "small_cap": {
        "title": "Small Cap & High-Beta Stocks (NSE Live)",
        "items": [
            _nse_item("IRFC.NS", "Indian Railway Finance Corp Ltd"),
            _nse_item("SUZLON.NS", "Suzlon Energy Ltd"),
            _nse_item("IREDA.NS", "Indian Renewable Energy Dev Agency"),
            _nse_item("RVNL.NS", "Rail Vikas Nigam Ltd"),
            _nse_item("HFCL.NS", "HFCL Ltd"),
            _nse_item("JPPOWER.NS", "Jaiprakash Power Ventures Ltd"),
            _nse_item("YESBANK.NS", "Yes Bank Ltd"),
            _nse_item("GTLINFRA.NS", "GTL Infrastructure Ltd"),
        ],
    },
    "under_5": {
        "title": "NSE Stocks Under ₹5 (Live Filter)",
        "max_price": 5.0,
        "items": [
            _nse_item("GTLINFRA.NS", "GTL Infrastructure Ltd"),
            _nse_item("FCSSOFT.NS", "FCS Software Solutions Ltd"),
            _nse_item("GVKPIL.NS", "GVK Power & Infrastructure Ltd"),
            _nse_item("SUVIDHAA.NS", "Suvidhaa Infoserve Ltd"),
            _nse_item("RCOM.NS", "Reliance Communications Ltd"),
            _nse_item("RHFL.NS", "Reliance Home Finance Ltd"),
            _nse_item("DISHTV.NS", "Dish TV India Ltd"),
        ],
    },
    "under_10": {
        "title": "NSE Stocks Under ₹10 (Live Filter)",
        "max_price": 10.0,
        "items": [
            _nse_item("GTLINFRA.NS", "GTL Infrastructure Ltd"),
            _nse_item("FCSSOFT.NS", "FCS Software Solutions Ltd"),
            _nse_item("GVKPIL.NS", "GVK Power & Infrastructure Ltd"),
            _nse_item("SUVIDHAA.NS", "Suvidhaa Infoserve Ltd"),
            _nse_item("RCOM.NS", "Reliance Communications Ltd"),
            _nse_item("RHFL.NS", "Reliance Home Finance Ltd"),
            _nse_item("DISHTV.NS", "Dish TV India Ltd"),
        ],
    },
    "under_50": {
        "title": "NSE Stocks Under ₹50 (Live Filter)",
        "max_price": 50.0,
        "items": [
            _nse_item("YESBANK.NS", "Yes Bank Ltd"),
            _nse_item("SUZLON.NS", "Suzlon Energy Ltd"),
            _nse_item("IOB.NS", "Indian Overseas Bank"),
            _nse_item("UCOBANK.NS", "UCO Bank"),
            _nse_item("RENUKA.NS", "Shree Renuka Sugars Ltd"),
            _nse_item("TRIDENT.NS", "Trident Ltd"),
            _nse_item("JPPOWER.NS", "Jaiprakash Power Ventures Ltd"),
            _nse_item("IDEA.NS", "Vodafone Idea Ltd"),
        ],
    },
    "under_100": {
        "title": "NSE Stocks Under ₹100 (Live Filter)",
        "max_price": 100.0,
        "items": [
            _nse_item("NHPC.NS", "NHPC Ltd"),
            _nse_item("SJVN.NS", "SJVN Ltd"),
            _nse_item("SOUTHBANK.NS", "South Indian Bank Ltd"),
            _nse_item("IRFC.NS", "Indian Railway Finance Corp Ltd"),
            _nse_item("RELINFRA.NS", "Reliance Infrastructure Ltd"),
            _nse_item("YESBANK.NS", "Yes Bank Ltd"),
            _nse_item("SUZLON.NS", "Suzlon Energy Ltd"),
            _nse_item("UCOBANK.NS", "UCO Bank"),
        ],
    },
    "under_1000": {
        "title": "NSE Stocks Under ₹1,000 (Live Filter)",
        "max_price": 1000.0,
        "items": [
            _nse_item("SBIN.NS", "State Bank of India"),
            _nse_item("ITC.NS", "ITC Ltd"),
            _nse_item("TATASTEEL.NS", "Tata Steel Ltd"),
            _nse_item("TATAPOWER.NS", "Tata Power Company Ltd"),
            _nse_item("TMPV.NS", "Tata Motors Passenger Vehicles Ltd"),
            _nse_item("ONGC.NS", "Oil & Natural Gas Corp Ltd"),
            _nse_item("COALINDIA.NS", "Coal India Ltd"),
            _nse_item("IRFC.NS", "Indian Railway Finance Corp Ltd"),
        ],
    },
    "defence": {
        "title": "Defence Sector Stocks (NSE Live)",
        "items": [
            _nse_item("HAL.NS", "Hindustan Aeronautics Ltd"),
            _nse_item("BEL.NS", "Bharat Electronics Ltd"),
            _nse_item("MAZDOCK.NS", "Mazagon Dock Shipbuilders Ltd"),
            _nse_item("BDL.NS", "Bharat Dynamics Ltd"),
            _nse_item("COCHINSHIP.NS", "Cochin Shipyard Ltd"),
        ],
    },
    "bank": {
        "title": "Banking Sector Stocks (NSE Live)",
        "items": [
            _nse_item("HDFCBANK.NS", "HDFC Bank Ltd"),
            _nse_item("ICICIBANK.NS", "ICICI Bank Ltd"),
            _nse_item("SBIN.NS", "State Bank of India"),
            _nse_item("KOTAKBANK.NS", "Kotak Mahindra Bank Ltd"),
            _nse_item("AXISBANK.NS", "Axis Bank Ltd"),
            _nse_item("INDUSINDBK.NS", "IndusInd Bank Ltd"),
        ],
    },
    "sugar": {
        "title": "Sugar Sector Stocks (NSE Live)",
        "items": [
            _nse_item("BALRAMCHIN.NS", "Balrampur Chini Mills Ltd"),
            _nse_item("RENUKA.NS", "Shree Renuka Sugars Ltd"),
            _nse_item("EIDPARRY.NS", "E.I.D.-Parry (India) Ltd"),
            _nse_item("TRIVENI.NS", "Triveni Engineering & Industries Ltd"),
        ],
    },
    "pharma": {
        "title": "Pharma & Healthcare Stocks (NSE Live)",
        "items": [
            _nse_item("SUNPHARMA.NS", "Sun Pharmaceutical Industries Ltd"),
            _nse_item("CIPLA.NS", "Cipla Ltd"),
            _nse_item("DRREDDY.NS", "Dr. Reddy's Laboratories Ltd"),
            _nse_item("DIVISLAB.NS", "Divi's Laboratories Ltd"),
            _nse_item("LUPIN.NS", "Lupin Ltd"),
        ],
    },
    "automobile": {
        "title": "Automobile Sector Stocks (NSE Live)",
        "items": [
            _nse_item("TMPV.NS", "Tata Motors Passenger Vehicles Ltd"),
            _nse_item("M&M.NS", "Mahindra & Mahindra Ltd"),
            _nse_item("MARUTI.NS", "Maruti Suzuki India Ltd"),
            _nse_item("BAJAJ-AUTO.NS", "Bajaj Auto Ltd"),
            _nse_item("EICHERMOT.NS", "Eicher Motors Ltd"),
        ],
    },
    "adani": {
        "title": "Adani Group Stocks (NSE Live)",
        "items": [
            _nse_item("ADANIENT.NS", "Adani Enterprises Ltd"),
            _nse_item("ADANIPORTS.NS", "Adani Ports & SEZ Ltd"),
            _nse_item("ADANIPOWER.NS", "Adani Power Ltd"),
            _nse_item("ADANIGREEN.NS", "Adani Green Energy Ltd"),
            _nse_item("AWL.NS", "AWL Agri Business Ltd"),
        ],
    },
    "anil_ambani": {
        "title": "Anil Ambani Group Stocks (NSE Live)",
        "items": [
            _nse_item("RPOWER.NS", "Reliance Power Ltd"),
            _nse_item("RELINFRA.NS", "Reliance Infrastructure Ltd"),
            _nse_item("RCOM.NS", "Reliance Communications Ltd"),
            _nse_item("RHFL.NS", "Reliance Home Finance Ltd"),
        ],
    },
    "bajaj": {
        "title": "Bajaj Group Stocks (NSE Live)",
        "items": [
            _nse_item("BAJFINANCE.NS", "Bajaj Finance Ltd"),
            _nse_item("BAJAJFINSV.NS", "Bajaj Finserv Ltd"),
            _nse_item("BAJAJ-AUTO.NS", "Bajaj Auto Ltd"),
            _nse_item("BAJAJHLDNG.NS", "Bajaj Holdings & Investment Ltd"),
        ],
    },
    "godrej": {
        "title": "Godrej Group Stocks (NSE Live)",
        "items": [
            _nse_item("GODREJCP.NS", "Godrej Consumer Products Ltd"),
            _nse_item("GODREJPROP.NS", "Godrej Properties Ltd"),
            _nse_item("GODREJIND.NS", "Godrej Industries Ltd"),
            _nse_item("GODREJAGRO.NS", "Godrej Agrovet Ltd"),
        ],
    },
    "tata": {
        "title": "Tata Group Stocks (NSE Live)",
        "items": [
            _nse_item("TCS.NS", "Tata Consultancy Services Ltd"),
            _nse_item("TMPV.NS", "Tata Motors Passenger Vehicles Ltd"),
            _nse_item("TATASTEEL.NS", "Tata Steel Ltd"),
            _nse_item("TATAPOWER.NS", "Tata Power Company Ltd"),
            _nse_item("TITAN.NS", "Titan Company Ltd"),
            _nse_item("TRENT.NS", "Trent Ltd"),
        ],
    },
}

AMFI_MF_SCHEMES: List[Dict[str, str]] = [
    {"scheme_code": "122639", "category": "Flexi Cap", "amc": "PPFAS Mutual Fund", "tags": "equity,screener,invest,all_amcs"},
    {"scheme_code": "120716", "category": "Large Cap", "amc": "UTI Mutual Fund", "tags": "large_cap,equity,all_amcs"},
    {"scheme_code": "118989", "category": "Mid Cap", "amc": "HDFC Mutual Fund", "tags": "mid_cap,hdfc,equity,all_amcs"},
    {"scheme_code": "120503", "category": "ELSS Tax Saver", "amc": "Axis Mutual Fund", "tags": "elss,axis,equity,all_amcs"},
    {"scheme_code": "119598", "category": "Large Cap", "amc": "SBI Mutual Fund", "tags": "sbi,large_cap,equity,all_amcs"},
    {"scheme_code": "120586", "category": "Large Cap", "amc": "ICICI Prudential AMC", "tags": "icici,large_cap,equity,all_amcs"},
    {"scheme_code": "118778", "category": "Small Cap", "amc": "Nippon India Mutual Fund", "tags": "nippon,small_cap,equity,all_amcs"},
    {"scheme_code": "119835", "category": "Debt / Liquid", "amc": "SBI Mutual Fund", "tags": "sbi,debt,all_amcs"},
]

MF_SUBFILTER_META: Dict[str, Dict[str, str]] = {
    "sbi": {"title": "SBI Mutual Fund Live NAVs", "search": "SBI Direct Growth"},
    "icici": {"title": "ICICI Prudential Mutual Fund Live NAVs", "search": "ICICI Prudential Direct Growth"},
    "axis": {"title": "Axis Mutual Fund Live NAVs", "search": "Axis Direct Growth"},
    "nippon": {"title": "Nippon India Mutual Fund Live NAVs", "search": "Nippon India Direct Growth"},
    "hdfc": {"title": "HDFC Mutual Fund Live NAVs", "search": "HDFC Direct Growth"},
    "all_amcs": {"title": "Top AMFI Registered Fund Houses (Live)", "search": ""},
    "large_cap": {"title": "Large Cap Mutual Funds (Live AMFI)", "search": "Large Cap Direct Growth"},
    "mid_cap": {"title": "Mid Cap Mutual Funds (Live AMFI)", "search": "Mid Cap Direct Growth"},
    "small_cap": {"title": "Small Cap Mutual Funds (Live AMFI)", "search": "Small Cap Direct Growth"},
    "elss": {"title": "ELSS Tax Saver Funds (Live AMFI)", "search": "ELSS Tax Saver Direct Growth"},
    "equity": {"title": "Equity Mutual Funds (Live AMFI)", "search": "Flexi Cap Direct Growth"},
    "debt": {"title": "Debt & Liquid Mutual Funds (Live AMFI)", "search": "Liquid Fund Direct Growth"},
    "nfo": {"title": "New Fund Offers & Recent Direct Launches", "search": "Nifty Index Direct Growth"},
    "screener": {"title": "Mutual Fund Live Screener (1Y Sort)", "search": ""},
    "invest": {"title": "Top Direct Growth Mutual Funds", "search": ""},
}


def _q4(val: float | int | None) -> str:
    if val is None:
        return "0.0000"
    return str(Decimal(str(val)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


async def _fetch_yahoo_chart_quote(
    client: httpx.AsyncClient, item: Dict[str, str]
) -> Dict[str, Any] | None:
    sym = item["symbol"]
    try:
        r = await client.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}",
            params={"range": "5d", "interval": "1d"},
            headers=HEADERS,
        )
        r.raise_for_status()
        result = (r.json().get("chart", {}).get("result") or [None])[0]
        if not result:
            return None
        meta = result.get("meta", {})
        q_arr = (result.get("indicators", {}).get("quote") or [{}])[0]
        closes = [c for c in (q_arr.get("close") or []) if c is not None]
        vols = [v for v in (q_arr.get("volume") or []) if v is not None]
        ltp = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
        if ltp is None:
            return None
        prev_close = (
            meta.get("chartPreviousClose")
            or meta.get("previousClose")
            or (closes[-2] if len(closes) >= 2 else ltp)
        )
        ltp_f = float(ltp)
        prev_f = float(prev_close) if prev_close else ltp_f
        change = ltp_f - prev_f
        pct = (change / prev_f * 100.0) if prev_f > 0 else 0.0
        ts_arr = result.get("timestamp") or []
        ts_iso = (
            datetime.fromtimestamp(ts_arr[-1], tz=timezone.utc).replace(tzinfo=None).isoformat()
            if ts_arr
            else datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        )
        return {
            "symbol": sym,
            "display": item["display"],
            "name": item["name"],
            "currency": item["currency"],
            "nse_symbol": item.get("nse_symbol") or None,
            "filter_id": item.get("filter_id"),
            "ltp": _q4(ltp_f),
            "prev_close": _q4(prev_f),
            "change": _q4(change),
            "pct_change": _q4(pct),
            "volume": int(meta.get("regularMarketVolume") or (vols[-1] if vols else 0) or 0),
            "high52": _q4(meta.get("fiftyTwoWeekHigh")) if meta.get("fiftyTwoWeekHigh") else None,
            "low52": _q4(meta.get("fiftyTwoWeekLow")) if meta.get("fiftyTwoWeekLow") else None,
            "timestamp": ts_iso,
            "source": "yahoo_finance",
        }
    except Exception as exc:
        logger.warning("Yahoo feed error for %s: %s", sym, exc)
        return None


async def _fetch_nse_special_stocks(subfilter: str) -> Dict[str, Any]:
    session = get_market_session_status()
    items: List[Dict[str, Any]] = []
    title_map = {
        "bonus": "NSE Live Bonus Corporate Actions",
        "splits": "NSE Live Stock Split Corporate Actions",
        "52w_high": "NSE Live 52-Week High Stocks",
        "52w_low": "NSE Live 52-Week Low Stocks",
        "top_gainer": "NSE Top Gainers (NIFTY Live)",
        "top_loser": "NSE Top Losers (NIFTY Live)",
    }

    async with httpx.AsyncClient(headers=HEADERS, timeout=12.0, follow_redirects=True) as client:
        try:
            await client.get("https://www.nseindia.com/")
            if subfilter in {"bonus", "splits"}:
                r = await client.get("https://www.nseindia.com/api/corporates-corporateActions?index=equities")
                rows = r.json() if r.status_code == 200 and isinstance(r.json(), list) else []
                kw = "bonus" if subfilter == "bonus" else "split"
                matched = [x for x in rows if kw in (x.get("subject") or "").lower()]
                source_rows = matched if matched else rows[:8]
                quote_targets = [
                    _nse_item(f"{x['symbol']}.NS", f"{x.get('comp', x['symbol'])} · {x.get('subject', '')} (Ex: {x.get('exDate', '-')})")
                    for x in source_rows[:8]
                    if x.get("symbol")
                ]
                if quote_targets:
                    res = await asyncio.gather(*(_fetch_yahoo_chart_quote(client, qt) for qt in quote_targets))
                    items = [x for x in res if x is not None]
            elif subfilter in {"52w_high", "52w_low"}:
                ep = (
                    "https://www.nseindia.com/api/live-analysis-data-52weekhighstock"
                    if subfilter == "52w_high"
                    else "https://www.nseindia.com/api/live-analysis-data-52weeklowstock"
                )
                r = await client.get(ep)
                rows = (r.json().get("data") or []) if r.status_code == 200 else []
                for row in rows[:12]:
                    sym = row.get("symbol")
                    if not sym:
                        continue
                    ltp = row.get("ltp") or 0
                    chg = row.get("change") or 0
                    pct = row.get("pChange") or 0
                    items.append(
                        {
                            "symbol": f"{sym}.NS",
                            "display": sym,
                            "name": f"{row.get('comapnyName') or sym} (52W: ₹{row.get('new52WHL', '-')})",
                            "currency": "INR",
                            "nse_symbol": sym,
                            "ltp": _q4(ltp),
                            "prev_close": _q4(row.get("prevClose") or ltp),
                            "change": _q4(chg),
                            "pct_change": _q4(pct),
                            "volume": 0,
                            "timestamp": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
                            "source": "nseindia.com",
                        }
                    )
            elif subfilter in {"top_gainer", "top_loser"}:
                ep = (
                    "https://www.nseindia.com/api/live-analysis-variations?index=gainers"
                    if subfilter == "top_gainer"
                    else "https://www.nseindia.com/api/live-analysis-variations?index=loosers"
                )
                r = await client.get(ep)
                nifty_rows = ((r.json().get("NIFTY") or {}).get("data") or []) if r.status_code == 200 else []
                for row in nifty_rows[:10]:
                    sym = row.get("symbol")
                    if not sym:
                        continue
                    ltp = float(row.get("ltp") or 0)
                    prev = float(row.get("prev_price") or ltp)
                    pct = float(row.get("perChange") or 0)
                    items.append(
                        {
                            "symbol": f"{sym}.NS",
                            "display": sym,
                            "name": f"{sym} · Vol: {row.get('trade_quantity', '-')}",
                            "currency": "INR",
                            "nse_symbol": sym,
                            "ltp": _q4(ltp),
                            "prev_close": _q4(prev),
                            "change": _q4(ltp - prev),
                            "pct_change": _q4(pct),
                            "volume": 0,
                            "timestamp": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
                            "source": "nseindia.com",
                        }
                    )
        except Exception as exc:
            logger.warning("NSE screener fallback for %s: %s", subfilter, exc)

        # Dynamic live fallback via Yahoo NIFTY basket if NSE upstream returned empty
        if not items:
            fallback_list = YAHOO_BUNDLES["stocks"]
            res = await asyncio.gather(*(_fetch_yahoo_chart_quote(client, it) for it in fallback_list))
            items = [x for x in res if x is not None]
            if subfilter == "top_gainer":
                items.sort(key=lambda x: float(x["pct_change"]), reverse=True)
            elif subfilter == "top_loser":
                items.sort(key=lambda x: float(x["pct_change"]))

    return {
        "category": "stocks",
        "subfilter": subfilter,
        "title": title_map.get(subfilter, "Live NSE Screener"),
        "market_status": session.status.value,
        "market_reason": session.reason,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "items": items,
    }


async def fetch_yahoo_bundle(category: str, subfilter: str | None = None) -> Dict[str, Any]:
    sub = subfilter.strip().lower() if subfilter else None
    redis = get_redis()
    cache_key = f"invexia:livefeed:{category}:{sub or 'all'}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    if category == "stocks" and sub in {"bonus", "splits", "52w_high", "52w_low", "top_gainer", "top_loser"}:
        payload = await _fetch_nse_special_stocks(sub)
        if payload["items"]:
            await redis.setex(cache_key, 45, json.dumps(payload))
        return payload

    title = None
    max_price: float | None = None
    if category == "stocks" and sub in STOCK_SCREENER_GROUPS:
        spec = STOCK_SCREENER_GROUPS[sub]
        items = spec["items"]
        title = spec["title"]
        max_price = spec.get("max_price")
    else:
        items = YAHOO_BUNDLES[category]

    async with httpx.AsyncClient(timeout=12.0) as client:
        results = await asyncio.gather(*(_fetch_yahoo_chart_quote(client, it) for it in items))
        quotes = [r for r in results if r is not None]

        if max_price is not None:
            quotes = [q for q in quotes if float(q["ltp"]) <= max_price]

        # If looking up Indices with gift_nifty, attempt live GIFT Nifty quote from NSE marketStatus
        if category == "indices":
            try:
                r_nse = await client.get("https://www.nseindia.com/api/marketStatus", headers=HEADERS, timeout=6.0)
                if r_nse.status_code == 200:
                    gn = r_nse.json().get("giftnifty")
                    if isinstance(gn, dict) and gn.get("LASTPRICE"):
                        lp = float(str(gn["LASTPRICE"]).replace(",", ""))
                        chg = float(str(gn.get("DAYCHANGE") or 0).replace(",", ""))
                        pct = float(str(gn.get("PERCHANGE") or 0).replace("%", "").strip())
                        quotes.insert(
                            0,
                            {
                                "symbol": "^NSEI",
                                "display": "GIFT NIFTY",
                                "name": f"NSE IX GIFT Nifty ({gn.get('EXPIRYDATE', 'Current')})",
                                "currency": "INR",
                                "nse_symbol": "NIFTY50",
                                "filter_id": "gift_nifty",
                                "ltp": _q4(lp),
                                "prev_close": _q4(lp - chg),
                                "change": _q4(chg),
                                "pct_change": _q4(pct),
                                "volume": 0,
                                "timestamp": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
                                "source": "nseindia.com",
                            },
                        )
            except Exception:
                pass
            if sub:
                quotes.sort(key=lambda x: 0 if x.get("filter_id") == sub else 1)

    session = get_market_session_status()
    payload = {
        "category": category,
        "subfilter": sub,
        "title": title,
        "market_status": session.status.value,
        "market_reason": session.reason,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "items": quotes,
    }
    if quotes:
        await redis.setex(cache_key, 45, json.dumps(payload))
    return payload


async def fetch_live_chart_series(symbol: str, interval: str = "1d", period: str = "6mo") -> Dict[str, Any]:
    clean_sym = symbol.strip().upper()
    redis = get_redis()
    cache_key = f"invexia:livechart:{clean_sym}:{interval}:{period}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    async with httpx.AsyncClient(timeout=12.0) as client:
        r = await client.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{clean_sym}",
            params={"range": period, "interval": interval},
            headers=HEADERS,
        )
        r.raise_for_status()
        result = (r.json().get("chart", {}).get("result") or [None])[0]
        if not result:
            return {"symbol": clean_sym, "candles": []}

    ts_arr = result.get("timestamp") or []
    q_arr = (result.get("indicators", {}).get("quote") or [{}])[0]
    adj_arr = (result.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose")
    candles = []
    for i, ts_val in enumerate(ts_arr):
        o = (q_arr.get("open") or [None] * len(ts_arr))[i]
        h = (q_arr.get("high") or [None] * len(ts_arr))[i]
        l = (q_arr.get("low") or [None] * len(ts_arr))[i]
        c = (q_arr.get("close") or [None] * len(ts_arr))[i]
        v = (q_arr.get("volume") or [0] * len(ts_arr))[i]
        if None in (o, h, l, c):
            continue
        ac = adj_arr[i] if adj_arr and i < len(adj_arr) and adj_arr[i] is not None else c
        factor = (float(ac) / float(c)) if float(c) > 0 else 1.0
        candles.append(
            {
                "timestamp": datetime.fromtimestamp(ts_val, tz=timezone.utc).replace(tzinfo=None).isoformat(),
                "open": _q4(float(o) * factor),
                "high": _q4(float(h) * factor),
                "low": _q4(float(l) * factor),
                "close": _q4(float(c) * factor),
                "adj_close": _q4(ac),
                "volume": int(v or 0),
            }
        )

    payload = {
        "symbol": clean_sym,
        "currency": result.get("meta", {}).get("currency", "INR"),
        "candles": candles,
    }
    if candles:
        await redis.setex(cache_key, 60, json.dumps(payload))
    return payload


async def fetch_live_ipos(subfilter: str | None = None) -> Dict[str, Any]:
    sub = subfilter.strip().lower() if subfilter else None
    redis = get_redis()
    cache_key = f"invexia:livefeed:ipo:{sub or 'all'}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    items: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(headers=HEADERS, timeout=12.0, follow_redirects=True) as client:
        try:
            await client.get("https://www.nseindia.com/")
            r_curr, r_up = await asyncio.gather(
                client.get("https://www.nseindia.com/api/ipo-current-issue"),
                client.get("https://www.nseindia.com/api/all-upcoming-issues?category=ipo"),
                return_exceptions=True,
            )
            for resp, default_status in ((r_curr, "Active"), (r_up, "Forthcoming")):
                if isinstance(resp, Exception) or resp.status_code != 200:
                    continue
                data = resp.json()
                if not isinstance(data, list):
                    continue
                for row in data:
                    sub_times = row.get("noOfTime")
                    status_val = row.get("status") or default_status
                    items.append(
                        {
                            "symbol": row.get("symbol") or "",
                            "company_name": row.get("companyName") or "",
                            "issue_price": row.get("issuePrice") or "TBA",
                            "start_date": row.get("issueStartDate") or "",
                            "end_date": row.get("issueEndDate") or "",
                            "issue_size": row.get("issueSize") or "",
                            "status": status_val,
                            "subscription_times": f"{float(sub_times):.2f}x" if sub_times else None,
                            "series": row.get("series") or "EQ",
                            "allotment_note": "Verify PAN allotment on NSE / Registrar once basis finalizes" if sub == "allotment" else None,
                            "source": "nseindia.com",
                        }
                    )
        except Exception as exc:
            logger.warning("NSE IPO feed error: %s", exc)

    if sub == "upcoming":
        items.sort(key=lambda x: 0 if "Forthcoming" in str(x["status"]) or "Active" in str(x["status"]) else 1)

    payload = {
        "category": "ipo",
        "subfilter": sub,
        "title": "NSE IPO Allotment & Active Bids" if sub == "allotment" else "Live Active & Upcoming NSE IPOs",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "items": items,
    }
    if items:
        await redis.setex(cache_key, 120, json.dumps(payload))
    return payload


async def _fetch_single_mf_detail(
    client: httpx.AsyncClient, code: str, category: str = "Mutual Fund", amc: str = ""
) -> Dict[str, Any] | None:
    try:
        r = await client.get(f"https://api.mfapi.in/mf/{code}", timeout=10.0)
        r.raise_for_status()
        raw = r.json()
        meta = raw.get("meta") or {}
        data = raw.get("data") or []
        if not data:
            return None
        latest = data[0]
        prev = data[1] if len(data) >= 2 else latest
        nav_now = float(latest["nav"])
        nav_prev = float(prev["nav"])
        chg = nav_now - nav_prev
        pct = (chg / nav_prev * 100.0) if nav_prev > 0 else 0.0

        one_yr_pct = None
        if len(data) >= 245:
            nav_1y = float(data[min(248, len(data) - 1)]["nav"])
            if nav_1y > 0:
                one_yr_pct = _q4((nav_now - nav_1y) / nav_1y * 100.0)

        return {
            "scheme_code": str(code),
            "scheme_name": meta.get("scheme_name") or f"Scheme {code}",
            "amc": meta.get("fund_house") or amc or "AMFI Fund House",
            "category": meta.get("scheme_category") or category,
            "nav": _q4(nav_now),
            "nav_date": latest["date"],
            "change": _q4(chg),
            "pct_change": _q4(pct),
            "return_1y_pct": one_yr_pct,
            "source": "amfi_mfapi",
        }
    except Exception as exc:
        logger.warning("MFAPI fetch failed for %s: %s", code, exc)
        return None


async def fetch_live_mutual_funds(subfilter: str | None = None) -> Dict[str, Any]:
    sub = subfilter.strip().lower() if subfilter else None
    redis = get_redis()
    cache_key = f"invexia:livefeed:mutual_funds:{sub or 'all'}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    meta_info = MF_SUBFILTER_META.get(sub or "", {"title": "Live AMFI Mutual Fund NAVs", "search": ""})
    search_term = meta_info.get("search", "")
    items: List[Dict[str, Any]] = []

    async with httpx.AsyncClient(headers=HEADERS, timeout=12.0) as client:
        if search_term:
            try:
                r = await client.get("https://api.mfapi.in/mf/search", params={"q": search_term})
                if r.status_code == 200 and isinstance(r.json(), list):
                    matches = [m for m in r.json() if "growth" in (m.get("schemeName") or "").lower()][:6]
                    if not matches:
                        matches = r.json()[:6]
                    res = await asyncio.gather(*(_fetch_single_mf_detail(client, str(m["schemeCode"])) for m in matches))
                    items = [x for x in res if x is not None]
            except Exception as exc:
                logger.warning("MF search failed for %s: %s", search_term, exc)

        if not items:
            selected = AMFI_MF_SCHEMES
            if sub:
                filtered = [s for s in AMFI_MF_SCHEMES if sub in s["tags"].split(",")]
                if filtered:
                    selected = filtered
            res = await asyncio.gather(
                *(_fetch_single_mf_detail(client, s["scheme_code"], s["category"], s["amc"]) for s in selected)
            )
            items = [x for x in res if x is not None]
            if sub == "screener":
                items.sort(key=lambda x: float(x["return_1y_pct"] or -999), reverse=True)

    payload = {
        "category": "mutual_funds",
        "subfilter": sub,
        "title": meta_info["title"],
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "items": items,
    }
    if items:
        await redis.setex(cache_key, 300, json.dumps(payload))
    return payload


async def search_live_mutual_funds(q: str, limit: int = 5) -> List[Dict[str, Any]]:
    clean = q.strip()
    if len(clean) < 2:
        return []
    redis = get_redis()
    cache_key = f"invexia:mfsearch:{clean.lower()}:{limit}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    out: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(headers=HEADERS, timeout=12.0) as client:
        for attempt in range(2):
            try:
                r = await client.get("https://api.mfapi.in/mf/search", params={"q": clean})
                if r.status_code == 200 and isinstance(r.json(), list):
                    rows = r.json()[:limit]
                    out = [
                        {
                            "scheme_code": str(row["schemeCode"]),
                            "scheme_name": row["schemeName"],
                        }
                        for row in rows
                        if row.get("schemeCode") and row.get("schemeName")
                    ]
                    if out:
                        break
            except Exception as exc:
                logger.warning("AMFI live search error (attempt %s): %s", attempt + 1, exc)
            if attempt == 0:
                await asyncio.sleep(0.5)

        if not out:
            matched_codes = [
                s["scheme_code"]
                for s in AMFI_MF_SCHEMES
                if clean.lower() in f"{s['amc']} {s['category']} {s['tags']}".lower()
            ][:limit]
            if matched_codes:
                details = await asyncio.gather(
                    *(_fetch_single_mf_detail(client, code) for code in matched_codes)
                )
                out = [
                    {
                        "scheme_code": str(item["scheme_code"]),
                        "scheme_name": item["scheme_name"],
                    }
                    for item in details
                    if item is not None
                ]

    if out:
        await redis.setex(cache_key, 300, json.dumps(out))
    return out


async def fetch_mf_nav_history(scheme_code: str) -> Dict[str, Any]:
    clean_code = scheme_code.strip()
    redis = get_redis()
    cache_key = f"invexia:mfhist:{clean_code}"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    async with httpx.AsyncClient(headers=HEADERS, timeout=12.0) as client:
        r = await client.get(f"https://api.mfapi.in/mf/{clean_code}")
        r.raise_for_status()
        raw = r.json()

    meta = raw.get("meta") or {}
    rows = raw.get("data") or []
    candles = []
    for row in reversed(rows[:260]):
        try:
            dt = datetime.strptime(row["date"], "%d-%m-%Y")
            nav = _q4(float(row["nav"]))
            candles.append(
                {
                    "timestamp": dt.isoformat(),
                    "open": nav,
                    "high": nav,
                    "low": nav,
                    "close": nav,
                    "adj_close": nav,
                    "volume": 0,
                }
            )
        except Exception:
            continue

    payload = {
        "scheme_code": clean_code,
        "scheme_name": meta.get("scheme_name", clean_code),
        "fund_house": meta.get("fund_house", ""),
        "candles": candles,
    }
    if candles:
        await redis.setex(cache_key, 600, json.dumps(payload))
    return payload


async def fetch_live_market_news() -> Dict[str, Any]:
    redis = get_redis()
    cache_key = "invexia:livefeed:news"
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)

    urls = [
        ("Economic Times Markets", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"),
        ("Google News India Business", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en"),
    ]
    items: List[Dict[str, str]] = []
    async with httpx.AsyncClient(headers=HEADERS, timeout=10.0, follow_redirects=True) as client:
        for source_name, url in urls:
            try:
                r = await client.get(url)
                if r.status_code != 200:
                    continue
                root = ET.fromstring(r.text)
                for node in root.findall("./channel/item")[:10]:
                    title = (node.findtext("title") or "").strip()
                    link = (node.findtext("link") or "").strip()
                    pub_date = (node.findtext("pubDate") or "").strip()
                    if title and link:
                        items.append(
                            {
                                "title": title,
                                "link": link,
                                "published_at": pub_date,
                                "source": source_name,
                            }
                        )
            except Exception as exc:
                logger.warning("RSS fetch warning for %s: %s", source_name, exc)

    seen_titles: set[str] = set()
    unique_items: List[Dict[str, str]] = []
    for it in items:
        key = it["title"].lower()
        if key not in seen_titles:
            seen_titles.add(key)
            unique_items.append(it)

    payload = {
        "category": "news",
        "title": "Live Indian Financial & Market News",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "items": unique_items[:16],
    }
    if unique_items:
        await redis.setex(cache_key, 180, json.dumps(payload))
    return payload
