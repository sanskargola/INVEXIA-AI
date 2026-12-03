from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app


def test_batch_quotes_live_nse(apply_test_migrations: None) -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/stocks/batch-quotes?symbols=RELIANCE,TCS,TMPV,IRFC&exchange=NSE")
        assert resp.status_code == 200
        body = resp.json()
        assert body["market_status"]["status"] in {"PRE_OPEN", "LIVE", "MARKET_CLOSED"}
        quotes = body["quotes"]
        assert len(quotes) == 4
        returned_symbols = {q["symbol"] for q in quotes}
        assert {"RELIANCE", "TCS", "TMPV", "IRFC"}.issubset(returned_symbols)
        for q in quotes:
            assert Decimal(str(q["ltp"])) > Decimal("0")


def test_live_feed_categories_and_charts(apply_test_migrations: None) -> None:
    with TestClient(app) as client:
        for cat in ("stocks", "indices", "fno", "etf", "commodities", "metals", "us_stocks"):
            resp = client.get(f"/api/v1/stocks/live-feed/{cat}")
            assert resp.status_code == 200, f"{cat} failed: {resp.text}"
            data = resp.json()
            assert data["category"] == cat
            assert data["market_status"] in {"PRE_OPEN", "LIVE", "MARKET_CLOSED"}
            assert len(data["items"]) >= 3
            for item in data["items"]:
                assert Decimal(str(item["ltp"])) > Decimal("0")

        # Cascading Mega-Menu Subfilter checks (Stocks & Mutual Funds & Search MF)
        for sub in ("defence", "tata", "under_5", "under_50", "52w_high", "top_gainer", "bonus"):
            sub_resp = client.get(f"/api/v1/stocks/live-feed/stocks?subfilter={sub}")
            assert sub_resp.status_code == 200, f"stocks subfilter {sub} failed: {sub_resp.text}"
            sub_data = sub_resp.json()
            assert sub_data["subfilter"] == sub
            assert len(sub_data["items"]) >= 1
            if sub == "under_5":
                for row in sub_data["items"]:
                    assert Decimal(str(row["ltp"])) <= Decimal("5")

        mf_sub = client.get("/api/v1/stocks/live-feed/mutual_funds?subfilter=sbi")
        assert mf_sub.status_code == 200
        assert len(mf_sub.json()["items"]) >= 1

        mf_search = client.get("/api/v1/stocks/search-mf?q=SBI")
        assert mf_search.status_code == 200
        assert len(mf_search.json()) >= 1

        ipo_resp = client.get("/api/v1/stocks/live-feed/ipo")
        assert ipo_resp.status_code == 200
        assert ipo_resp.json()["category"] == "ipo"
        assert isinstance(ipo_resp.json()["items"], list)

        mf_resp = client.get("/api/v1/stocks/live-feed/mutual_funds")
        assert mf_resp.status_code == 200
        mf_data = mf_resp.json()
        assert mf_data["category"] == "mutual_funds"
        assert len(mf_data["items"]) >= 4
        for mf in mf_data["items"]:
            assert Decimal(str(mf["nav"])) > Decimal("0")
            assert mf["scheme_code"]

        news_resp = client.get("/api/v1/stocks/live-feed/news")
        assert news_resp.status_code == 200
        news_data = news_resp.json()
        assert news_data["category"] == "news"
        assert len(news_data["items"]) >= 3
        for item in news_data["items"]:
            assert item["title"]
            assert item["link"].startswith("http")

        bad_resp = client.get("/api/v1/stocks/live-feed/invalid_cat")
        assert bad_resp.status_code == 404

        chart_resp = client.get("/api/v1/stocks/live-chart?symbol=GC=F&interval=1d&period=1mo")
        assert chart_resp.status_code == 200
        chart_data = chart_resp.json()
        assert chart_data["symbol"] == "GC=F"
        assert len(chart_data["candles"]) >= 5
        assert Decimal(str(chart_data["candles"][-1]["close"])) > Decimal("0")

        mf_hist_resp = client.get("/api/v1/stocks/mf-history/122639")
        assert mf_hist_resp.status_code == 200
        mf_hist = mf_hist_resp.json()
        assert mf_hist["scheme_code"] == "122639"
        assert len(mf_hist["candles"]) >= 50
        assert Decimal(str(mf_hist["candles"][-1]["close"])) > Decimal("0")

