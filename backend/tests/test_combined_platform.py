from decimal import Decimal
import uuid

from fastapi.testclient import TestClient

from app.main import app


def _register_and_headers(client: TestClient) -> dict[str, str]:
    email = f"combined_{uuid.uuid4().hex[:8]}@example.com"
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Quant Trader", "password": "Password123!"},
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_paper_broker_limit_cancel_deposit_risk_and_csv(apply_test_migrations: None) -> None:
    with TestClient(app) as client:
        headers = _register_and_headers(client)

        # Deposit 10,000 INR
        dep = client.post("/api/v1/paper/deposit", json={"amount": 10000}, headers=headers)
        assert dep.status_code == 200, dep.text
        assert Decimal(dep.json()["available_balance"]) == Decimal("110000.0000")

        # Market BUY 2 RELIANCE
        buy = client.post(
            "/api/v1/paper/orders",
            json={"symbol": "RELIANCE", "exchange": "NSE", "side": "BUY", "order_type": "MARKET", "product_type": "CNC", "quantity": 2},
            headers=headers,
        )
        assert buy.status_code == 200, buy.text
        assert buy.json()["status"] == "FILLED"
        fill_px = Decimal(str(buy.json()["avg_fill_price"]))
        assert fill_px > Decimal("0")

        # Unmarketable low LIMIT BUY -> OPEN with cash hold -> Cancel releases reserve
        low_limit = (fill_px * Decimal("0.5")).quantize(Decimal("0.05"))
        lim = client.post(
            "/api/v1/paper/orders",
            json={"symbol": "RELIANCE", "exchange": "NSE", "side": "BUY", "order_type": "LIMIT", "product_type": "CNC", "quantity": 1, "limit_price": str(low_limit)},
            headers=headers,
        )
        assert lim.status_code == 200, lim.text
        assert lim.json()["status"] == "OPEN"
        cancel = client.post(f"/api/v1/paper/orders/{lim.json()['id']}/cancel", headers=headers)
        assert cancel.status_code == 200
        assert cancel.json()["status"] == "CANCELLED"

        # Parametric Risk + CSV Audit Report
        risk = client.get("/api/v1/paper/risk", headers=headers)
        assert risk.status_code == 200, risk.text
        assert Decimal(str(risk.json()["exposure_inr"])) > Decimal("0")
        assert Decimal(str(risk.json()["var_95_1d_inr"])) >= Decimal("0")

        rep = client.get("/api/v1/paper/report", headers=headers)
        assert rep.status_code == 200
        assert "RELIANCE" in rep.text

        # Close open position
        summary = client.get("/api/v1/paper/summary", headers=headers).json()
        pos_id = summary["positions"][0]["id"]
        closed = client.post(f"/api/v1/paper/positions/{pos_id}/close", headers=headers)
        assert closed.status_code == 200
        assert closed.json()["status"] == "FILLED"


def test_ml_tier_ensemble_algo_backtest_alerts_and_copilot(apply_test_migrations: None) -> None:
    with TestClient(app) as client:
        headers = _register_and_headers(client)

        # Free tier check
        models = client.get("/api/v1/predictions/models", headers=headers).json()["models"]
        keys = {m["key"] for m in models}
        assert {"linear_regression", "random_forest", "svm", "xgboost", "lstm", "gru", "transformer"}.issubset(keys)

        locked = client.get("/api/v1/predictions/RELIANCE?model=xgboost", headers=headers)
        assert locked.status_code == 403

        copilot_locked = client.post("/api/v1/copilot/chat", json={"message": "Analyze RELIANCE", "symbol": "RELIANCE"}, headers=headers)
        assert copilot_locked.status_code == 403

        # Baseline Linear Regression train & forecast on live NSE history
        tr = client.post("/api/v1/predictions/RELIANCE/train?model=linear_regression", headers=headers)
        assert tr.status_code == 200, tr.text
        pred = client.get("/api/v1/predictions/RELIANCE?model=linear_regression", headers=headers)
        assert pred.status_code == 200, pred.text
        assert Decimal(str(pred.json()["predicted_close"])) > Decimal("0")

        # Upgrade user to Pro Quant in MySQL
        upg = client.post("/api/v1/users/subscription/activate", json={"plan_code": "PREMIUM_MONTHLY"}, headers=headers)
        assert upg.status_code == 200, upg.text

        # Weighted Ensemble across tabular models (fast) + persisted evaluations
        ens = client.get("/api/v1/predictions/RELIANCE/ensemble?include_deep=false", headers=headers)
        assert ens.status_code == 200, ens.text
        assert len(ens.json()["models"]) >= 3
        assert ens.json()["signal"] in {"BUY", "SELL", "HOLD"}

        evals = client.get("/api/v1/predictions/RELIANCE/evaluations", headers=headers)
        assert evals.status_code == 200
        assert len(evals.json()) >= 1

        # Backtesting & Algo Deploy + Kill Switch
        bt = client.post(
            "/api/v1/algo/backtest",
            json={"strategy_code": "RSI_MEAN_REVERSION", "symbol": "RELIANCE", "exchange": "NSE", "timeframe": "1d", "period": "1y", "initial_capital": 100000},
            headers=headers,
        )
        assert bt.status_code == 200, bt.text
        assert len(bt.json()["equity_curve"]) >= 60

        dep = client.post(
            "/api/v1/algo/deployments",
            json={"strategy_code": "RSI_MEAN_REVERSION", "symbol": "RELIANCE", "exchange": "NSE", "mode": "INTRADAY", "timeframe": "5m", "max_position_qty": 10, "max_daily_loss_inr": 2000},
            headers=headers,
        )
        assert dep.status_code == 200, dep.text
        kill = client.post("/api/v1/algo/deployments/kill-all", headers=headers)
        assert kill.status_code == 200
        assert kill.json()["killed_count"] >= 1

        # Fundamentals, Sentiment, Alerts & AI Copilot
        fund = client.get("/api/v1/analytics/RELIANCE/fundamentals")
        assert fund.status_code == 200, fund.text
        assert fund.json()["symbol"] == "RELIANCE"

        sent = client.get("/api/v1/analytics/RELIANCE/sentiment")
        assert sent.status_code == 200, sent.text
        assert sent.json()["label"] in {"BULLISH", "BEARISH", "NEUTRAL"}

        alt = client.post(
            "/api/v1/alerts",
            json={"symbol": "RELIANCE", "exchange": "NSE", "condition": "PRICE_ABOVE", "target_value": 50000},
            headers=headers,
        )
        assert alt.status_code == 201, alt.text
        assert alt.json()["is_active"] is True

        chat = client.post("/api/v1/copilot/chat", json={"message": "Summarize live trend", "symbol": "RELIANCE"}, headers=headers)
        assert chat.status_code == 200, chat.text
        assert "SEBI Educational Disclaimer" in chat.json()["content"]
