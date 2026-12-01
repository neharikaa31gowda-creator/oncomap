"""OncoMap — TCGA pan-cancer gene-expression research platform.

FastAPI backend serving a synthetic-data classifier, subtype discovery and
gene-to-cohort mapping. ALL expression data is synthetic demo data generated
in app/synthetic.py — this is a research prototype, NOT a diagnostic tool.
"""

import io
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import models as ml
from app.cohorts import COHORT_BY_ID, COHORT_IDS, COHORTS
from app.database import Prediction, TrainingRun, get_db, init_db
from app.genes import GENES, gene_info, search_genes
from app.synthetic import dataset_summary, generate_dataset, generate_sample

init_db()

app = FastAPI(
    title="OncoMap",
    description=(
        "TCGA pan-cancer gene-expression research platform. "
        "Trains a cohort classifier on synthetic demo data, discovers subtypes "
        "and maps genes to anatomical sites. Research only — not a diagnostic tool."
    ),
    version="1.0.0",
)

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

# In-memory trained state (metrics are also persisted in SQLite).
STATE: dict = {
    "trained": False,
    "dataset": generate_dataset(),
    "bundle": None,
    "subtypes": {},
}


# ---------- request models ----------

class PredictRequest(BaseModel):
    sample_id: str = ""
    values: dict[str, float] = Field(default_factory=dict)


class DemoPredictRequest(BaseModel):
    cohort: str


class SubtypeRequest(BaseModel):
    cohort: str
    k: int | None = Field(default=None, ge=2, le=4)


class ReportRequest(BaseModel):
    format: str = "markdown"


# ---------- helpers ----------

def _require_trained() -> dict:
    if not STATE["trained"] or STATE["bundle"] is None:
        raise HTTPException(
            status_code=409,
            detail="No model trained yet. Call POST /api/train first.",
        )
    return STATE["bundle"]


def _record_prediction(
    db: Session,
    sample_id: str,
    source: str,
    values: dict,
    result: dict,
) -> None:
    db.add(
        Prediction(
            sample_id=sample_id,
            source=source,
            input_json=json.dumps(values),
            predicted_cohort=result["predicted_cohort"],
            confidence=str(result["confidence"]),
            probabilities_json=json.dumps(result["probabilities"]),
            top_genes_json=json.dumps(result["top_genes"]),
        )
    )
    db.commit()


def _validate_values(values: dict) -> dict[str, float]:
    if not isinstance(values, dict):
        raise HTTPException(status_code=400, detail="values must be an object of gene -> number.")
    unknown = sorted(set(values.keys()) - set(GENES))
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown genes (not in the {len(GENES)}-gene panel): {', '.join(unknown[:8])}",
        )
    cleaned: dict[str, float] = {}
    for gene, val in values.items():
        try:
            num = float(val)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail=f"Value for {gene} is not a number.")
        if np.isnan(num) or np.isinf(num):
            raise HTTPException(status_code=400, detail=f"Value for {gene} is not finite.")
        cleaned[gene] = num
    return cleaned


def _nearest_subtype(bundle: dict, values: dict[str, float], predicted: str) -> int | None:
    subtypes = STATE["subtypes"].get(predicted)
    if not subtypes:
        return None
    lr = bundle["fitted"]["logistic"]
    row = pd.DataFrame(
        [{gene: float(values.get(gene, bundle["medians"][gene])) for gene in GENES}]
    )
    selected = lr[:-1].transform(row)
    coords = bundle["pca_model"].transform(selected)[0]
    centres = np.array([c["centre"] for c in subtypes["clusters"]])
    dists = np.linalg.norm(centres - coords, axis=1)
    return int(np.argmin(dists))


# ---------- health & metadata ----------

@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "oncomap",
        "trained": STATE["trained"],
        "synthetic_data": True,
        "research_only": True,
    }


@app.get("/api/cohorts")
def list_cohorts():
    return {"cohorts": COHORTS}


@app.get("/api/cohorts/{cohort_id}")
def get_cohort(cohort_id: str):
    cohort = COHORT_BY_ID.get(cohort_id.upper())
    if cohort is None:
        raise HTTPException(status_code=404, detail=f"Unknown cohort: {cohort_id}")
    return cohort


@app.get("/api/genes")
def list_genes(q: str = Query(default="", description="Substring search, e.g. BRCA")):
    found = search_genes(q)
    return {"count": len(found), "genes": found}


@app.get("/api/genes/{symbol}")
def get_gene(symbol: str):
    info = gene_info(symbol)
    if info is None:
        raise HTTPException(
            status_code=404, detail=f"Gene {symbol.upper()} is not in the panel."
        )
    return info


# ---------- dataset ----------

@app.get("/api/dataset/summary")
def dataset_summary_endpoint():
    return dataset_summary(STATE["dataset"])


@app.get("/api/dataset/download")
def dataset_download():
    csv_text = STATE["dataset"].to_csv(index=False)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=oncomap_synthetic_expression.csv"
        },
    )


# ---------- training ----------

@app.post("/api/train")
def train(db: Session = Depends(get_db)):
    df = STATE["dataset"]
    result = ml.train_models(df)
    bundle = {
        "fitted": result["_fitted"],
        "medians": result["_medians"],
        "pca_model": result["_pca_model"],
        "pca_coords": np.array(result["pca"]["coords"]),
        "y": result["_y"],
        "selected_genes": result["selected_genes"],
        "marker_genes": result["marker_genes"],
        "rf_top_genes": result["random_forest_top_genes"],
        "metrics": result["models"],
    }
    STATE["bundle"] = bundle
    STATE["trained"] = True
    STATE["subtypes"] = {}
    run = TrainingRun(
        n_samples=result["n_samples"],
        n_genes=result["n_genes"],
        metrics_json=json.dumps(result["models"]),
        markers_json=json.dumps(result["marker_genes"]),
        selected_genes_json=json.dumps(result["selected_genes"]),
    )
    db.add(run)
    db.commit()
    return {
        "trained": True,
        "run_id": run.id,
        "n_samples": result["n_samples"],
        "n_genes": result["n_genes"],
        "selected_genes": result["selected_genes"],
        "models": result["models"],
        "marker_genes": result["marker_genes"],
        "random_forest_top_genes": result["random_forest_top_genes"],
        "pca_explained_variance": result["pca"]["explained_variance_ratio"],
        "note": "Metrics are cross-validated on synthetic demo data.",
    }


@app.get("/api/model/status")
def model_status():
    bundle = STATE["bundle"]
    return {
        "trained": STATE["trained"],
        "n_samples": int(len(STATE["dataset"])),
        "n_genes": len(GENES),
        "selected_genes": bundle["selected_genes"] if bundle else [],
        "subtypes_discovered": sorted(STATE["subtypes"].keys()),
    }


@app.get("/api/model/metrics")
def model_metrics():
    bundle = _require_trained()
    return {
        "models": bundle["metrics"],
        "marker_genes": bundle["marker_genes"],
        "random_forest_top_genes": bundle["rf_top_genes"],
        "selected_genes": bundle["selected_genes"],
        "note": "Metrics are 5-fold cross-validated on synthetic demo data.",
    }


# ---------- prediction ----------

@app.post("/api/predict")
def predict(req: PredictRequest, db: Session = Depends(get_db)):
    bundle = _require_trained()
    values = _validate_values(req.values)
    result = ml.predict_with_contributions(bundle, values)
    result["nearest_subtype_cluster"] = _nearest_subtype(
        bundle, values, result["predicted_cohort"]
    )
    result["sample_id"] = req.sample_id
    _record_prediction(db, req.sample_id, "manual", values, result)
    return result


@app.post("/api/predict/demo")
def predict_demo(req: DemoPredictRequest, db: Session = Depends(get_db)):
    bundle = _require_trained()
    cohort = req.cohort.upper()
    if cohort not in COHORT_BY_ID:
        raise HTTPException(status_code=404, detail=f"Unknown cohort: {req.cohort}")
    sample = generate_sample(cohort)  # fresh synthetic sample, new random draw
    result = ml.predict_with_contributions(bundle, sample["values"])
    result["nearest_subtype_cluster"] = _nearest_subtype(
        bundle, sample["values"], result["predicted_cohort"]
    )
    result["sample_id"] = sample["sample"]
    result["true_cohort"] = cohort
    result["correct"] = result["predicted_cohort"] == cohort
    result["values"] = {g: round(v, 3) for g, v in sample["values"].items()}
    _record_prediction(db, sample["sample"], "demo", sample["values"], result)
    return result


@app.post("/api/predict/upload")
def predict_upload(file: UploadFile = File(...), db: Session = Depends(get_db)):
    bundle = _require_trained()
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a .csv file.")
    try:
        raw = file.file.read()
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {exc}")
    if df.empty:
        raise HTTPException(status_code=400, detail="The uploaded CSV has no sample rows.")
    gene_cols = [c for c in df.columns if c in GENES]
    if not gene_cols:
        raise HTTPException(
            status_code=400,
            detail=f"No panel gene columns found. Expected gene names such as {', '.join(GENES[:5])}.",
        )
    ids = (
        df["sample"].astype(str).tolist()
        if "sample" in df.columns
        else [f"sample_{i + 1}" for i in range(len(df))]
    )
    results = []
    for i, (_, row) in enumerate(df.iterrows()):
        values: dict[str, float] = {}
        for gene in gene_cols:
            try:
                val = float(row[gene])
            except (TypeError, ValueError):
                continue
            if np.isfinite(val):
                values[gene] = val
        if not values:
            raise HTTPException(
                status_code=400, detail=f"Row {i + 1} has no numeric gene values."
            )
        result = ml.predict_with_contributions(bundle, values)
        result["nearest_subtype_cluster"] = _nearest_subtype(
            bundle, values, result["predicted_cohort"]
        )
        result["sample_id"] = ids[i]
        _record_prediction(db, ids[i], "upload", values, result)
        results.append(
            {
                "sample": ids[i],
                "predicted_cohort": result["predicted_cohort"],
                "confidence": result["confidence"],
                "probabilities": result["probabilities"],
                "top_genes": result["top_genes"],
            }
        )
    return {"count": len(results), "results": results}


@app.get("/api/history")
def history(db: Session = Depends(get_db)):
    rows = (
        db.query(Prediction)
        .order_by(Prediction.id.desc())
        .limit(50)
        .all()
    )
    return {
        "count": len(rows),
        "predictions": [
            {
                "id": r.id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "sample_id": r.sample_id,
                "source": r.source,
                "predicted_cohort": r.predicted_cohort,
                "confidence": r.confidence,
                "probabilities": json.loads(r.probabilities_json or "{}"),
                "top_genes": json.loads(r.top_genes_json or "[]"),
            }
            for r in rows
        ],
    }


# ---------- subtypes & exploration ----------

@app.post("/api/subtypes/discover")
def discover_subtypes(req: SubtypeRequest):
    bundle = _require_trained()
    cohort = req.cohort.upper()
    if cohort not in COHORT_BY_ID:
        raise HTTPException(status_code=404, detail=f"Unknown cohort: {req.cohort}")
    try:
        result = ml.discover_subtypes(
            STATE["dataset"], bundle["pca_coords"], cohort, k=req.k
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    STATE["subtypes"][cohort] = result
    return result


@app.get("/api/explore/pca")
def explore_pca(limit: int = Query(default=300, ge=10, le=720)):
    bundle = _require_trained()
    coords = bundle["pca_coords"]
    rng = np.random.default_rng(7)
    idx = rng.permutation(len(coords))[:limit]
    points = [
        {
            "x": round(float(coords[i][0]), 3),
            "y": round(float(coords[i][1]), 3),
            "cohort": str(bundle["y"][i]),
            "sample": STATE["dataset"]["sample"].iloc[i],
        }
        for i in sorted(idx.tolist())
    ]
    return {
        "points": points,
        "count": len(points),
        "explained_variance_ratio": [
            round(float(v), 4)
            for v in bundle["pca_model"].explained_variance_ratio_
        ],
        "note": "PCA fitted on synthetic training data (scaled, selected genes).",
    }


# ---------- reports ----------

@app.post("/api/reports")
def make_report(req: ReportRequest, db: Session = Depends(get_db)):
    run = db.query(TrainingRun).order_by(TrainingRun.id.desc()).first()
    if run is None:
        raise HTTPException(
            status_code=409, detail="No training run yet. Call POST /api/train first."
        )
    metrics = json.loads(run.metrics_json)
    markers = json.loads(run.markers_json)
    fmt = req.format.lower()
    if fmt not in ("json", "markdown"):
        raise HTTPException(status_code=400, detail="format must be 'json' or 'markdown'.")
    if fmt == "json":
        return {
            "format": "json",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "run_id": run.id,
            "n_samples": run.n_samples,
            "n_genes": run.n_genes,
            "synthetic_data": True,
            "research_only": True,
            "models": metrics,
            "marker_genes": markers,
        }
    lines = [
        "# OncoMap — Training Report",
        "",
        "_Synthetic demo data only. Research prototype — not a diagnostic tool._",
        "",
        f"- Training run: #{run.id} ({run.created_at.isoformat() if run.created_at else ''})",
        f"- Samples: {run.n_samples} synthetic samples across 6 TCGA cohorts",
        f"- Genes: {run.n_genes} in the expression panel",
        "",
        "## Model comparison (5-fold cross-validated, synthetic data)",
        "",
        "| Model | Accuracy | Balanced accuracy | Macro F1 |",
        "| --- | --- | --- | --- |",
    ]
    for name, m in metrics.items():
        lines.append(
            f"| {name} | {m['accuracy']:.3f} | {m['balanced_accuracy']:.3f} | {m['macro_f1']:.3f} |"
        )
    lines += ["", "## Top marker genes per cohort (logistic-regression coefficients)", ""]
    for cohort, genes in markers.items():
        top = ", ".join(g["gene"] for g in genes[:5])
        lines.append(f"- **{cohort}**: {top}")
    lines += [
        "",
        "## Disclaimer",
        "",
        "All metrics are computed on synthetic demo data generated for this "
        "project. They describe how the models behave on that demo data only "
        "and must not be presented as real TCGA performance or clinical accuracy.",
    ]
    return {"format": "markdown", "content": "\n".join(lines)}


# ---------- frontend ----------

@app.get("/", include_in_schema=False)
def root():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
