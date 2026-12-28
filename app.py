import os
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from networksecurity.pipeline.training_pipeline import TrainingPipeline
from networksecurity.logging.logger import logging
from networksecurity.utils.main_utils.utils import load_object
from networksecurity.utils.ml_utils.model.estimator import NetworkModel

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = Path(os.getenv("MODEL_DIR", BASE_DIR / "final_model"))
SCHEMA_PATH = BASE_DIR / "data_schema" / "schema.yaml"
app = FastAPI(title="Network Security Phishing Detector", version="1.0.0")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
logging.info("Network Security API initialized")


@app.get("/", include_in_schema=False)
async def index():
    return RedirectResponse(url="/docs")


@app.get("/health")
async def health():
    return {"status": "ok", "model_available":
            (MODEL_DIR / "model.pkl").is_file() and (MODEL_DIR / "preprocessor.pkl").is_file()}


@app.post("/train")
async def train_route():
    try:
        logging.info("Training endpoint requested")
        artifact = TrainingPipeline().run_pipeline()
        logging.info("Training endpoint completed successfully")
        return {"message": "Training completed", "model_path": artifact.trained_model_file_path,
                "test_metrics": {"f1": artifact.test_metric_artifact.f1_score,
                                 "precision": artifact.test_metric_artifact.precision_score,
                                 "recall": artifact.test_metric_artifact.recall_score}}
    except Exception as exc:
        logging.exception("Training endpoint failed")
        raise HTTPException(status_code=500, detail=f"Training failed: {exc}") from exc


@app.post("/predict", response_class=HTMLResponse)
async def predict_route(request: Request, file: UploadFile = File(...)):
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        logging.warning("Prediction rejected: upload was not a CSV")
        raise HTTPException(status_code=400, detail="Upload a CSV file.")
    try:
        logging.info("Prediction request received for file %s", file.filename)
        df = pd.read_csv(file.file)
        import yaml
        with SCHEMA_PATH.open(encoding="utf-8") as stream:
            schema_columns = yaml.safe_load(stream)["columns"]
        if isinstance(schema_columns, dict):
            required = [name for name in schema_columns if name != "Result"]
        else:
            required = [
                (next(iter(column)) if isinstance(column, dict) else column)
                for column in schema_columns
                if (next(iter(column)) if isinstance(column, dict) else column) != "Result"
            ]
        missing = [column for column in required if column not in df.columns]
        if missing:
            raise HTTPException(status_code=422, detail=f"CSV is missing required columns: {missing}")
        if df.empty:
            raise HTTPException(status_code=422, detail="CSV has no rows.")
        df = df.drop(columns=["Result"], errors="ignore")
        preprocessor = load_object(str(MODEL_DIR / "preprocessor.pkl"))
        model = load_object(str(MODEL_DIR / "model.pkl"))
        predictions = NetworkModel(preprocessor, model).predict(df)
        df["predicted_column"] = predictions
        df["predicted_label"] = pd.Series(predictions, index=df.index).map({-1: "phishing", 1: "legitimate", 0: "phishing"})
        table_html = df.to_html(classes="table table-striped", index=False, escape=True)
        logging.info("Prediction completed for %d rows", len(df))
        return templates.TemplateResponse("table.html", {"request": request, "table": table_html})
    except HTTPException:
        raise
    except Exception as exc:
        logging.exception("Prediction endpoint failed")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}") from exc


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
