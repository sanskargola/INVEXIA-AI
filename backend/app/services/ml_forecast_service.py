from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
import math
from pathlib import Path
from typing import Any, Callable
import uuid

from fastapi import HTTPException, status
import numpy as np
import pandas as pd
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis_client import get_redis
from app.models.ai_algo import MlEvaluation, MlModel, MlModelType, MlPrediction, PredictionSignal
from app.models.market import Timeframe
from app.providers import get_market_data_provider
from app.services.market_service import get_ohlcv_candles

MODEL_KEYS: dict[str, MlModelType] = {
    "linear_regression": MlModelType.LINEAR_REGRESSION,
    "random_forest": MlModelType.RANDOM_FOREST,
    "svm": MlModelType.SVM,
    "xgboost": MlModelType.XGBOOST,
    "lstm": MlModelType.LSTM,
    "gru": MlModelType.GRU,
    "transformer": MlModelType.TRANSFORMER,
}

PREMIUM_MODELS = {"random_forest", "svm", "xgboost", "lstm", "gru", "transformer"}
CACHE_TTL_SECONDS = 120
D4 = Decimal("0.0001")
D6 = Decimal("0.000001")
D8 = Decimal("0.00000001")


def _qd(val: float | Decimal, q: Decimal = D4) -> Decimal:
    return Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)


def _history_frame(candles) -> pd.DataFrame:
    rows = []
    for c in candles:
        close_f = float(c.close)
        adj_f = float(c.adj_close or c.close)
        factor = (adj_f / close_f) if close_f > 0 and adj_f > 0 else 1.0
        rows.append(
            {
                "Date": c.timestamp,
                "Open": float(c.open) * factor,
                "High": float(c.high) * factor,
                "Low": float(c.low) * factor,
                "Close": adj_f if adj_f > 0 else close_f,
                "Volume": max(0, int(float(c.volume) / max(factor, 1e-6))),
                "Adjusted Close": adj_f if adj_f > 0 else close_f,
            }
        )
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No live OHLCV history is available for this symbol yet.",
        )
    return pd.DataFrame(rows).sort_values("Date")


def _load_fns(model_key: str) -> tuple[Callable, Callable]:
    if model_key == "linear_regression":
        from ml.models.linear_regression import predict_stock, train_model
        return train_model, predict_stock
    if model_key == "random_forest":
        from ml.models.random_forest import predict_stock, train_model
        return train_model, predict_stock
    if model_key == "svm":
        from ml.models.svm import predict_stock, train_model
        return train_model, predict_stock
    if model_key == "xgboost":
        from ml.models.xgboost import predict_stock, train_model
        return train_model, predict_stock
    if model_key == "lstm":
        from ml.models.lstm import predict_stock, train_model
        return train_model, predict_stock
    if model_key == "gru":
        from ml.models.gru import predict_stock, train_model
        return train_model, predict_stock
    if model_key == "transformer":
        from ml.models.transformer import predict_stock, train_model
        return train_model, predict_stock
    raise HTTPException(status_code=400, detail=f"Unknown model '{model_key}'.")


async def _live_history(db: AsyncSession, symbol: str, exchange: str) -> tuple[Any, pd.DataFrame]:
    provider = get_market_data_provider()
    inst, candles, _status = await get_ohlcv_candles(
        db=db,
        provider=provider,
        symbol=symbol,
        interval="1d",
        period="2y",
        exchange=exchange,
    )
    return inst, _history_frame(candles)


def _cache_key(model_key: str, symbol: str) -> str:
    return f"invexia:pred:{model_key}:{symbol.upper()}"


def _extract_metrics_block(evaluation: dict[str, Any] | None) -> tuple[float, float, float, float, float]:
    """Normalize evaluation dicts returned by tabular, xgboost, and sequence packages."""
    if not isinstance(evaluation, dict):
        return 0.015, 0.02, 1.5, 50.0, 0.018
    block = evaluation.get("test") or evaluation.get("validation") or {}
    if "regression" in block and isinstance(block["regression"], dict):
        reg = block["regression"].get("model") or {}
        cls_acc = (block.get("classification") or {}).get("model", {}).get("accuracy")
    else:
        reg = block.get("model") or {}
        cls_acc = None

    mae = float(reg.get("mae") or 0.012)
    rmse = float(reg.get("rmse") or max(mae * 1.25, 0.015))
    r2 = float(reg.get("r2") or 0.0)
    mape = float(min(999.0, max(0.01, mae * 100.0)))
    dir_acc = float(cls_acc * 100.0) if cls_acc is not None else float(min(95.0, max(45.0, 52.0 + r2 * 25.0)))
    resid_std = max(rmse, 0.005)
    return mae, rmse, mape, dir_acc, resid_std


async def _persist_training_record(
    db: AsyncSession,
    inst: Any,
    model_key: str,
    history: pd.DataFrame,
    trained: dict[str, Any],
) -> MlModel:
    model_enum = MODEL_KEYS[model_key]
    evaluation = trained.get("evaluation") if isinstance(trained, dict) else {}
    mae, rmse, mape, dir_acc, resid_std = _extract_metrics_block(evaluation)

    await db.execute(
        update(MlModel)
        .where(
            MlModel.instrument_id == inst.id,
            MlModel.model_type == model_enum,
            MlModel.timeframe == Timeframe.D1,
            MlModel.is_active == True,
        )
        .values(is_active=False)
    )

    version = f"v{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4]}"
    artifact_path = str((evaluation or {}).get("artifact_path") or f"ml/saved_models/{model_key}/{inst.symbol}")
    bundle = trained.get("model") if isinstance(trained, dict) else None
    feature_cols = list(getattr(bundle, "feature_columns", [])) or ["Close", "Volume", "RSI 14", "MACD"]
    lookback = int(getattr(bundle, "sequence_length", 1))
    dates = pd.to_datetime(history["Date"])
    train_start = dates.iloc[0].to_pydatetime().replace(tzinfo=None)
    train_end = dates.iloc[-1].to_pydatetime().replace(tzinfo=None)

    ml_model = MlModel(
        instrument_id=inst.id,
        model_type=model_enum,
        timeframe=Timeframe.D1,
        version=version,
        artifact_path=artifact_path[:512],
        scaler_path=artifact_path[:512],
        lookback_window=lookback,
        feature_columns_json=feature_cols,
        hyperparams_json={"source": "live_ohlcv", "split": (evaluation or {}).get("split", {})},
        train_start_at=train_start,
        train_end_at=train_end,
        is_active=True,
    )
    db.add(ml_model)
    await db.flush()

    split = (evaluation or {}).get("split") or {}
    samples = int(split.get("test_samples") or split.get("validation_samples") or max(1, len(history) // 6))
    db.add(
        MlEvaluation(
            model_id=ml_model.id,
            instrument_id=inst.id,
            eval_start_at=train_start,
            eval_end_at=train_end,
            sample_count=samples,
            mae=_qd(mae, D4),
            rmse=_qd(rmse, D4),
            mape=_qd(mape, D4),
            directional_accuracy=_qd(dir_acc, D4),
            residual_std=_qd(resid_std, D6),
            ensemble_weight=Decimal("0.000000"),
        )
    )
    await db.commit()
    await db.refresh(ml_model)
    return ml_model


async def _latest_eval(db: AsyncSession, inst_id: int, model_enum: MlModelType) -> MlEvaluation | None:
    return await db.scalar(
        select(MlEvaluation)
        .join(MlModel, MlEvaluation.model_id == MlModel.id)
        .where(
            MlModel.instrument_id == inst_id,
            MlModel.model_type == model_enum,
            MlModel.is_active == True,
        )
        .order_by(MlEvaluation.evaluated_at.desc())
        .limit(1)
    )


async def predict_symbol(
    db: AsyncSession,
    symbol: str,
    model_key: str,
    exchange: str,
    plan_code: str,
    auto_train: bool = True,
) -> dict[str, Any]:
    model_key = model_key.strip().lower()
    if model_key not in MODEL_KEYS:
        raise HTTPException(status_code=400, detail="Unsupported forecasting model.")
    if model_key in PREMIUM_MODELS and plan_code == "FREE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "UPGRADE_REQUIRED",
                "feature": "ml_all_models",
                "message": "Pro plan is required for this model. Linear Regression is included on Free.",
            },
        )

    redis = get_redis()
    cached = await redis.get(_cache_key(model_key, symbol))
    if cached:
        payload = json.loads(cached)
        payload["cached"] = True
        return payload

    inst, history = await _live_history(db, symbol, exchange)
    train_fn, predict_fn = _load_fns(model_key)

    def _run_predict_or_train() -> tuple[dict[str, Any], dict[str, Any] | None]:
        try:
            return predict_fn(history, inst.symbol), None
        except FileNotFoundError:
            if not auto_train:
                raise
            trained = train_fn(history, inst.symbol)
            return predict_fn(history, inst.symbol), trained

    try:
        result, trained_info = await asyncio.to_thread(_run_predict_or_train)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Live forecast unavailable: {exc}",
        ) from exc

    if trained_info is not None:
        await _persist_training_record(db, inst, model_key, history, trained_info)

    ev = await _latest_eval(db, inst.id, MODEL_KEYS[model_key])
    resid = float(ev.residual_std) if ev else 0.018
    cur_close = float(result["current_close"])
    pred_ret = float(result.get("predicted_return") if result.get("predicted_return") is not None else 0.0)
    pred_close = float(result.get("predicted_close") if result.get("predicted_close") is not None else cur_close * (1.0 + pred_ret))
    ci_low = cur_close * math.exp(pred_ret - 1.96 * resid)
    ci_high = cur_close * math.exp(pred_ret + 1.96 * resid)

    # Persist individual forecast snapshot to MySQL
    sig = PredictionSignal.BUY if pred_ret > 0.003 else PredictionSignal.SELL if pred_ret < -0.003 else PredictionSignal.HOLD
    db.add(
        MlPrediction(
            instrument_id=inst.id,
            model_id=ev.model_id if ev else None,
            is_ensemble=False,
            timeframe=Timeframe.D1,
            reference_close=_qd(cur_close, D4),
            predicted_log_return=_qd(math.log(max(pred_close, 1e-6) / max(cur_close, 1e-6)), D8),
            predicted_price=_qd(pred_close, D4),
            expected_pct_change=_qd(pred_ret * 100.0, D4),
            ci_lower_price=_qd(ci_low, D4),
            ci_upper_price=_qd(ci_high, D4),
            signal=sig,
            confidence_score=_qd(float(ev.directional_accuracy) if ev else 55.0, D4),
            target_timestamp=(datetime.now(timezone.utc) + timedelta(days=1)).replace(tzinfo=None),
        )
    )
    await db.commit()

    result["cached"] = False
    result["exchange"] = inst.exchange.value
    result["company_name"] = inst.company_name
    result["model_key"] = model_key
    result["ci_lower_price"] = round(ci_low, 4)
    result["ci_upper_price"] = round(ci_high, 4)
    result["signal"] = sig.value
    result["evaluation"] = (
        {
            "mae": float(ev.mae),
            "rmse": float(ev.rmse),
            "mape": float(ev.mape),
            "directional_accuracy": float(ev.directional_accuracy),
        }
        if ev
        else None
    )
    result["source"] = "live_ohlcv"
    await redis.set(_cache_key(model_key, symbol), json.dumps(result, default=str), ex=CACHE_TTL_SECONDS)
    return result


async def train_symbol(
    db: AsyncSession,
    symbol: str,
    model_key: str,
    exchange: str,
    plan_code: str,
) -> dict[str, Any]:
    model_key = model_key.strip().lower()
    if model_key not in MODEL_KEYS:
        raise HTTPException(status_code=400, detail="Unsupported forecasting model.")
    if model_key in PREMIUM_MODELS and plan_code == "FREE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "UPGRADE_REQUIRED",
                "feature": "ml_all_models",
                "message": "Pro subscription is required to train this model.",
            },
        )
    inst, history = await _live_history(db, symbol, exchange)
    train_fn, _predict_fn = _load_fns(model_key)

    try:
        trained = await asyncio.to_thread(train_fn, history, inst.symbol)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Training on live history failed: {exc}",
        ) from exc

    ml_model = await _persist_training_record(db, inst, model_key, history, trained)
    await get_redis().delete(_cache_key(model_key, symbol))
    evaluation = trained.get("evaluation") if isinstance(trained, dict) else None
    return {
        "symbol": inst.symbol,
        "exchange": inst.exchange.value,
        "model_key": model_key,
        "model_version": ml_model.version,
        "status": "trained",
        "rows": int(len(history)),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "evaluation": evaluation,
        "source": "live_ohlcv",
    }


async def ensemble_predict_symbol(
    db: AsyncSession,
    symbol: str,
    exchange: str,
    plan_code: str,
    include_deep_models: bool = True,
) -> dict[str, Any]:
    """Compute validation-performance-weighted ensemble prediction across available ML families."""
    keys = (
        ["linear_regression", "random_forest", "svm", "xgboost", "lstm", "gru", "transformer"]
        if (plan_code != "FREE" and include_deep_models)
        else ["linear_regression"]
        if plan_code == "FREE"
        else ["linear_regression", "random_forest", "svm", "xgboost"]
    )

    inst, history = await _live_history(db, symbol, exchange)
    breakdown: list[dict[str, Any]] = []
    for k in keys:
        try:
            pred = await predict_symbol(db, inst.symbol, k, inst.exchange.value, plan_code, auto_train=True)
            ev = pred.get("evaluation") or {}
            rmse = float(ev.get("rmse") or 0.02)
            dir_acc = float(ev.get("directional_accuracy") or 52.0)
            raw_score = (dir_acc / 100.0) / max(rmse, 0.002)
            breakdown.append(
                {
                    "model_key": k,
                    "model_name": pred.get("model_name", k),
                    "predicted_close": float(pred["predicted_close"]),
                    "predicted_return": float(pred["predicted_return"]),
                    "rmse": rmse,
                    "directional_accuracy": dir_acc,
                    "raw_weight": raw_score,
                }
            )
        except Exception:
            continue

    if not breakdown:
        raise HTTPException(status_code=422, detail="Could not compute ensemble across live history.")

    total_w = sum(b["raw_weight"] for b in breakdown) or 1.0
    for b in breakdown:
        b["weight"] = round(b["raw_weight"] / total_w, 4)

    current_close = float(history["Close"].iloc[-1])
    ens_ret = sum(b["predicted_return"] * b["weight"] for b in breakdown)
    ens_close = current_close * (1.0 + ens_ret)
    weighted_dir_acc = sum(b["directional_accuracy"] * b["weight"] for b in breakdown)
    avg_rmse = sum(b["rmse"] * b["weight"] for b in breakdown)
    ci_low = current_close * (1.0 + ens_ret - 1.96 * avg_rmse)
    ci_high = current_close * (1.0 + ens_ret + 1.96 * avg_rmse)
    signal = "BUY" if ens_ret > 0.0025 else "SELL" if ens_ret < -0.0025 else "HOLD"
    best = max(breakdown, key=lambda x: x["weight"])

    db.add(
        MlPrediction(
            instrument_id=inst.id,
            model_id=None,
            is_ensemble=True,
            timeframe=Timeframe.D1,
            reference_close=_qd(current_close, D4),
            predicted_log_return=_qd(math.log(max(ens_close, 1e-6) / max(current_close, 1e-6)), D8),
            predicted_price=_qd(ens_close, D4),
            expected_pct_change=_qd(ens_ret * 100.0, D4),
            ci_lower_price=_qd(ci_low, D4),
            ci_upper_price=_qd(ci_high, D4),
            signal=PredictionSignal(signal),
            confidence_score=_qd(weighted_dir_acc, D4),
            target_timestamp=(datetime.now(timezone.utc) + timedelta(days=1)).replace(tzinfo=None),
        )
    )
    await db.commit()

    return {
        "symbol": inst.symbol,
        "exchange": inst.exchange.value,
        "company_name": inst.company_name,
        "current_close": round(current_close, 4),
        "predicted_close": round(ens_close, 4),
        "predicted_return": ens_ret,
        "expected_pct_change": round(ens_ret * 100.0, 4),
        "ci_lower_price": round(ci_low, 4),
        "ci_upper_price": round(ci_high, 4),
        "signal": signal,
        "confidence_score": round(weighted_dir_acc, 2),
        "best_model": best["model_key"],
        "models": breakdown,
        "source": "live_ohlcv_ensemble",
    }


async def list_symbol_evaluations(db: AsyncSession, symbol: str, exchange: str = "NSE") -> list[dict[str, Any]]:
    inst, _ = await _live_history(db, symbol, exchange)
    rows = (
        await db.execute(
            select(MlEvaluation, MlModel)
            .join(MlModel, MlEvaluation.model_id == MlModel.id)
            .where(MlModel.instrument_id == inst.id, MlModel.is_active == True)
            .order_by(MlEvaluation.evaluated_at.desc())
        )
    ).all()
    return [
        {
            "model_type": m.model_type.value,
            "version": m.version,
            "lookback_window": m.lookback_window,
            "sample_count": ev.sample_count,
            "mae": float(ev.mae),
            "rmse": float(ev.rmse),
            "mape": float(ev.mape),
            "directional_accuracy": float(ev.directional_accuracy),
            "evaluated_at": ev.evaluated_at.isoformat(),
        }
        for ev, m in rows
    ]


def available_models(plan_code: str) -> list[dict[str, Any]]:
    out = []
    for key, label_enum in MODEL_KEYS.items():
        premium = key in PREMIUM_MODELS
        out.append(
            {
                "key": key,
                "name": label_enum.value.replace("_", " ").title(),
                "requires_premium": premium,
                "available": (not premium) or plan_code != "FREE",
            }
        )
    return out
