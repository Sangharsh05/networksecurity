# Network Security: phishing website classifier

A tabular machine learning project that classifies website feature records as phishing (`-1` in the source data) or legitimate (`1`). Training converts the source labels to `0` and `1`, where `0` means phishing and `1` means legitimate. The FastAPI prediction response shows both the numeric prediction and its label.

## Requirements

- Python 3.10 or 3.11
- The bundled `Network_Data/phisingData.csv` for the default local workflow
- MongoDB, AWS, and MLflow are optional integrations; the normal local run needs no cloud credentials

## Run locally on Windows PowerShell

From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

Train the full pipeline. The local CSV is used by default. In PowerShell, set the variable like this (with no trailing `\`):

```powershell
$env:DATA_SOURCE = "local"
python main.py
```

If your prompt looks like `D:\...>` and you are in Command Prompt (CMD), use this syntax instead:

```bat
set DATA_SOURCE=local
python main.py
```

Start the web service in a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
$env:DATA_SOURCE = "local"
python app.py
```

Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). `GET /health` reports whether both model files exist. `POST /train` trains again. `POST /predict` accepts a CSV with the 30 feature columns in `data_schema/schema.yaml` (the target `Result` column is optional) and returns a rendered table. The interactive API page also supports uploading the file.

Example PowerShell prediction request:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/predict" -F "file=@Network_Data/phisingData.csv"
```

The bundled dataset includes `Result`, which prediction ignores. To use a separate CSV for training, set `NETWORK_SECURITY_DATA_PATH` to its path. For MongoDB ingestion, set `DATA_SOURCE=mongodb` and provide `MONGODB_URL_KEY` or `MONGO_DB_URL`, then ensure the configured database and collection contain the schema columns. Keep real credentials in an untracked `.env` file or process environment, never in source code.

Optional integrations:

- MLflow: set `MLFLOW_TRACKING_URI` and any authentication variables required by that tracking server.
- S3 artifact sync: set `ENABLE_S3_SYNC=true`, configure AWS credentials and CLI, and set a valid bucket in `TRAINING_BUCKET_NAME`.

## Pipeline, start to finish

1. **Configuration:** `TrainingPipelineConfig` creates a timestamped run directory under `Artifacts/`. Component config objects define each stage's input/output paths.
2. **Ingestion:** `DataIngestion` reads the local CSV by default (or MongoDB when explicitly selected), removes Mongo `_id`, normalizes the string `na` marker, writes a feature-store snapshot, and makes an 80/20 train/test split.
3. **Validation:** `DataValidation` checks train and test headers against `data_schema/schema.yaml`, runs a per-column two-sample KS test, writes a YAML drift report, and copies accepted files into the validated artifact directory. A drift finding is recorded for review; it does not itself block training.
4. **Transformation:** `DataTransformation` separates `Result`, maps `-1` to `0`, fits a 3-neighbor KNN imputer on training features only, transforms both splits, and saves NumPy arrays and the fitted preprocessor. The training-fitted preprocessor is reused at inference.
5. **Training and selection:** `ModelTrainer` runs three-fold `GridSearchCV` with F1 scoring for logistic regression, decision tree, random forest, gradient boosting, and AdaBoost. It compares the best candidate for each model family by held-out test accuracy, then reports train/test precision, recall, and F1. The held-out test score is used for model selection, so it is an estimate rather than a fully untouched final benchmark.
6. **Persistence:** The selected estimator and preprocessing pipeline are saved separately under `final_model/`; a bundled `NetworkModel` is also written under the timestamped artifacts. Optional MLflow logging is enabled only by setting a tracking URI.
7. **Inference:** FastAPI reads an uploaded CSV, checks required feature columns, transforms them with the saved preprocessor, predicts with the saved estimator, and returns rows with numeric and human-readable labels.

## Project map

```text
app.py                              FastAPI health, training and prediction routes
main.py                             CLI entry point for the training pipeline
networksecurity/pipeline/           Pipeline orchestration
networksecurity/components/         Ingestion, validation, transformation, training
networksecurity/entity/             Stage configuration and artifact dataclasses
networksecurity/utils/              serialization, evaluation and model wrapper
data_schema/schema.yaml             required dataset feature and target schema
Network_Data/phisingData.csv        bundled source dataset
final_model/                        model and fitted preprocessor used by inference
Artifacts/<timestamp>/              per-run intermediate outputs and reports
```

## Interview walkthrough and likely questions

**What problem does it solve?** It takes precomputed website security features and predicts whether a record is phishing or legitimate. It is a tabular classifier; it does not fetch a URL or extract features from a live website.

**Why split preprocessing from the classifier?** The imputer is fitted on training data and reused on test and prediction data, preventing preprocessing from learning from test rows and keeping inference consistent. The model wrapper composes the two operations.

**Why use F1 for cross-validation and accuracy for final candidate comparison?** F1 balances precision and recall during hyperparameter search, which can be useful when phishing and legitimate errors have different costs. Accuracy is simple to compare but can hide class imbalance; production selection should use a business-aligned metric, likely phishing-class recall or F-beta, and threshold/cost analysis.

**What does the drift check mean?** A two-sample Kolmogorov–Smirnov test compares each train/test feature distribution at a 0.05 significance threshold. Small p-values are flagged in the report. This is a diagnostic, not proof of harmful drift; the current check runs on the split and does not compare against a separately versioned production baseline.

**How would you improve this for production?** Keep a truly untouched time-based or external test set; define a cost-sensitive selection metric; version datasets, schema, model and preprocessing together; validate types, nulls, ranges and class balance; compare live data to a training baseline; add authentication, upload-size limits, structured logs and monitoring; use a model registry and CI/CD; and add tests for schema rejection and end-to-end prediction.

**How is a prediction generated?** The API loads `preprocessor.pkl` and `model.pkl`, reads CSV feature rows, applies the same imputation learned during training, then calls the classifier. The source classes map to phishing `0` and legitimate `1` in the display labels.

**How do you run it?** Install the requirements in a Python 3.10/3.11 virtual environment, run `python main.py`, then `python app.py`, and use `/docs` to upload a feature CSV. The local dataset means MongoDB is not required.

## Notes

The files in `final_model/` are prebuilt artifacts and may have been serialized with a different scikit-learn version. If loading fails, retrain in the current environment before using `/predict`. Treat pickle files as trusted inputs only. The MongoDB/S3/MLflow features require separately configured services and credentials.
