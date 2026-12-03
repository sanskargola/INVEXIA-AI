# INVEXIA Linear Regression forecasting

This package trains a per-symbol, one-session-ahead Linear Regression model to
predict percentage returns from historical OHLCV data and causal technical
indicators. It does not retrieve market data or create predictions when the
requested model or valid history is unavailable; the FastAPI caller supplies
historical data and handles the raised exceptions.

## Files

- `ml/models/linear_regression/preprocess.py` validates market rows, builds
  indicators without looking ahead, and aligns the next-session return target.
- `ml/models/linear_regression/train.py` makes chronological 70%/15%/15%
  splits, fits preprocessing only on training rows, evaluates validation and
  test sets, and saves the artifact and report. It purges the boundary sample
  from each pre-test partition so next-day labels do not reach across a split.
- `ml/models/linear_regression/evaluate.py` calculates MAE, MSE, RMSE, and R²
  for the model and a zero-return baseline.
- `ml/models/linear_regression/model.py` persists/loads fitted pipelines and
  provides inference and metadata helpers.
- `ml/models/linear_regression/config.py` contains model settings and the
  default artifact directory.
- `ml/tests/test_linear_regression.py` covers causal features, invalid data,
  split/evaluation output, persistence, predictions, and unavailable data.

## Dependencies and setup

Python 3.10+ is recommended. Install dependencies from the repository root:

```powershell
python -m pip install -r requirements.txt
```

Required libraries are NumPy, Pandas, scikit-learn, and joblib. The Random
Forest and SVM models use scikit-learn; XGBoost requires `xgboost`; LSTM and
Transformer require PyTorch; training-curve plots require Matplotlib. Pytest
is used for tests.

The independent model packages are:

- `ml/models/random_forest/` — return regression, direction classification,
  validation selection, and feature importance.
- `ml/models/svm/` — scaled SVC classification and optional SVR return
  regression.
- `ml/models/xgboost/` — gradient-boosted regression/classification and tree
  importance reports.
- `ml/models/lstm/` — sequence-based LSTM return forecasting.
- `ml/models/transformer/` — sequence-based Transformer Encoder forecasting.

Each package saves its own per-symbol model artifacts under the corresponding
`ml/saved_models/<model>/` directory. These model families are intentionally
separate; installing their dependencies does not make one model depend on
another.

## Input data

Provide a chronological Pandas DataFrame with `Open`, `High`, `Low`, `Close`,
and `Volume` columns. `Adjusted Close` is optional. Column names are matched
case-insensitively and common spaces/underscores are accepted. A `Date` column
or DatetimeIndex is sorted chronologically; otherwise input row order is used.
Invalid OHLCV rows become missing and are excluded from target labels. The
final row has no target because its next-session close is not known.

Feature indicators use current and past observations only. Missing indicator
warm-up values are imputed by a median imputer fit exclusively on the training
partition. The imputer, scaler, and estimator are saved together. The
prediction return is converted to price using
`current_close * (1 + predicted_return)`.

## Training

```python
import pandas as pd
from ml.models.linear_regression import train_model

history = pd.read_csv("RELIANCE.csv", parse_dates=["Date"], index_col="Date")
result = train_model(history, symbol="RELIANCE")
print(result["evaluation"]["test"])
```

By default, this writes
`ml/saved_models/linear_regression/RELIANCE.joblib` and
`ml/saved_models/linear_regression/RELIANCE_evaluation.json`. Training requires
at least 20 labeled rows. For other Indian symbols, train with their own
historical DataFrame and symbol; each symbol gets a separate artifact.

## Prediction

```python
from ml.models.linear_regression import predict_stock

response = predict_stock(history, symbol="RELIANCE")
print(response)
```

Inference requires an existing symbol-specific model and at least 50 historical
rows. A response is JSON-compatible and contains `symbol`, `model_name`,
`prediction_horizon`, `current_close`, `predicted_return`, `predicted_close`,
`predicted_direction`, `model_version`, `prediction_timestamp`, and `status`.
The numeric values depend on the supplied data and fitted artifact; none are
hard-coded.

## Tests

Run from the repository root:

```powershell
python -m pytest ml/tests/test_linear_regression.py -q
```

Run all model tests after installing the full dependency set:

```powershell
python -m pytest ml/tests -q
```

Training and evaluation reports require real historical OHLCV data. No
performance numbers or sample stock predictions are included as real results;
the reports are generated from the supplied data when each model is trained.

## Random Forest, SVM, XGBoost, LSTM, and Transformer

The five additional modules each build one-session-ahead forecasts from the
same input contract: a chronologically ordered `pandas.DataFrame` with
`Open`, `High`, `Low`, `Close`, and `Volume` columns. An optional `Date` column
or DatetimeIndex is sorted before feature engineering. They do not download
exchange data. The application or caller supplies NSE/BSE daily history. Use
adjusted prices consistently when preparing history, since corporate actions
can otherwise distort returns.

All rolling indicators use the current and past observations only. The target
for a row is `(next_close / current_close) - 1`; the last row is unlabeled and
not used for supervised fitting. Training and validation are chronological
70%/15%/15% partitions, with the final target row at the train/validation
boundaries purged to avoid labels crossing partitions. SVM and sequence-model
scalers/imputers are fitted only on training observations. Indicators that
need a warm-up period are imputed from training data for estimators that
require complete inputs.

### Fit and predict

Use the model package directly from the project root (or your FastAPI
application). `history` is your own market DataFrame.

```python
from ml.models.random_forest import train_model, predict_stock

result = train_model(history, "TCS")
print(result["evaluation"]["test"])
print(predict_stock(history, "TCS"))
```

Equivalent primary APIs:

```python
from ml.models.svm import train_model as train_svm, predict_stock as predict_svm
from ml.models.xgboost import train_model as train_xgboost, predict_stock as predict_xgboost
from ml.models.lstm import train_model as train_lstm, predict_stock as predict_lstm
from ml.models.transformer import train_model as train_transformer, predict_stock as predict_transformer

svm_result = train_svm(history, "INFY")        # SVC + optional SVR
xgb_result = train_xgboost(history, "RELIANCE")
lstm_result = train_lstm(history, "TCS")       # defaults to a 30-session window
transformer_result = train_transformer(history, "TCS")  # defaults to 60 sessions
```

For a like-for-like held-out comparison, train both sequence models on the
same symbol/history and pass their fitted bundles to
`ml.models.transformer.compare_with_lstm(transformer_result["model"], lstm_result["model"], history)`.
It evaluates both on identical chronological test anchors.

Each `train_model` saves a per-symbol model/checkpoint and a
`<SYMBOL>_evaluation.json` report in its `ml/saved_models/<model>/` directory.
Inference loads that artifact if a fitted bundle is not passed. If the artifact
is missing, data are insufficient, or the latest row is unusable, inference
raises an explicit error; it never returns a made-up prediction. In production
code, catch these errors at the API boundary and return an appropriate
client-facing response.

Return/direction class thresholds default to -0.2% and +0.2% for Random Forest,
SVM, and XGBoost. Values between and including the thresholds are NEUTRAL.
Thresholds can be changed through the training function keyword arguments.
SVC class probabilities are `null` because probability calibration is not
enabled by default.
The three tree/SVM classifiers require at least 80 labeled rows to give the
longer rolling features and each chronological partition usable observations;
sequence models require enough data for their configured window and all three
chronological partitions.

### Model-specific details

- **Random Forest:** trains separate regression and classification pipelines,
  selects tree settings against validation data, uses balanced class weights,
  and records impurity-based feature importance for each head. Importance ranks
  are descriptive, not evidence that a feature causes returns.
- **SVM:** selects linear, RBF, or polynomial kernels using chronological
  validation; its pipeline contains training-fitted median imputation and
  standardization. SVR is trained by default and can be disabled with
  `train_svr=False`.
- **XGBoost:** trains independent XGBRegressor/XGBClassifier heads and reports
  gain, weight, and cover importance. SHAP is optional; install `shap` to call
  `explain_with_shap`. Early stopping is used when supported by the installed
  XGBoost sklearn API.
- **LSTM:** uses a real PyTorch LSTM over daily feature sequences, a
  training-only standardization state, validation early stopping, a learning
  rate scheduler, and CPU/GPU selection (`device="auto"` by default).
- **Transformer:** uses a PyTorch Transformer Encoder with sinusoidal
  positional encoding, multi-head self-attention, a causal attention mask,
  validation early stopping, and CPU/GPU selection. Attention/feature importance
  is not interpreted as causal market explanation.

LSTM and Transformer training write training-loss and held-out actual-vs-
predicted return/close plots alongside their evaluation JSON. Their reports
include MAE/MSE/RMSE/R² and a zero-return baseline. To change sequence length,
pass the corresponding config:

```python
from ml.models.lstm import LSTMConfig, train_model
result = train_model(history, "TCS", config=LSTMConfig(sequence_length=30, epochs=20))
```

```python
from ml.models.transformer import TransformerConfig, train_model
config = TransformerConfig(sequence_length=60, d_model=32, nhead=4, epochs=20)
result = train_model(history, "TCS", config=config)
```

### Evaluation and tests

Each training evaluation JSON contains chronological split sizes, selected
parameters where applicable, held-out model metrics and baseline metrics;
tree models also include feature importance. The repository has no real NSE/BSE
history bundled with the source, so no market performance result is asserted
here. Reports generated from synthetic unit-test fixtures are only test
evidence, not trading performance.

Run all unit tests from the project root:

```powershell
python -m pytest ml/tests -q
```
