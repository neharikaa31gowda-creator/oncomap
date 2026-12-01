"""Tests for OncoMap — synthetic data, gene lookup, training, prediction,
subtypes, PCA, dataset download and history."""

import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.cohorts import COHORT_IDS
from app.genes import GENES
from app.synthetic import SAMPLES_PER_COHORT, generate_dataset
from app.main import app

client = TestClient(app)


# ---------- synthetic generator ----------

def test_generator_determinism_and_shape():
    df1 = generate_dataset()
    df2 = generate_dataset()
    pd.testing.assert_frame_equal(df1, df2)
    assert len(df1) == 6 * SAMPLES_PER_COHORT
    assert set(df1["cancer_type"].unique()) == set(COHORT_IDS)
    assert set(df1.columns) >= set(GENES) | {"sample", "cancer_type"}


def test_generator_cohort_balance_and_ids():
    df = generate_dataset()
    counts = df["cancer_type"].value_counts()
    assert (counts == SAMPLES_PER_COHORT).all()
    assert df["sample"].str.startswith("TCGA-").all()
    assert df["sample"].is_unique


def test_marker_genes_upregulated_in_own_cohort():
    df = generate_dataset()
    # EGFR is a LUAD marker: its mean in LUAD should exceed its mean in BRCA.
    luad = df[df["cancer_type"] == "LUAD"]["EGFR"].mean()
    brca = df[df["cancer_type"] == "BRCA"]["EGFR"].mean()
    assert luad > brca + 0.5
    # BRCA1 is a BRCA marker: BRCA mean should exceed LUAD mean.
    assert df[df["cancer_type"] == "BRCA"]["BRCA1"].mean() > df[df["cancer_type"] == "LUAD"]["BRCA1"].mean() + 0.5


# ---------- metadata endpoints ----------

def test_health_and_cohorts():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["synthetic_data"] is True
    r = client.get("/api/cohorts")
    assert r.status_code == 200
    assert [c["id"] for c in r.json()["cohorts"]] == COHORT_IDS
    r = client.get("/api/cohorts/LUAD")
    assert r.status_code == 200
    assert r.json()["organ"] == "Lungs"
    assert client.get("/api/cohorts/XXXX").status_code == 404


def test_gene_lookup():
    r = client.get("/api/genes/EGFR")
    assert r.status_code == 200
    assert [c["cohort_id"] for c in r.json()["cohorts"]] == ["LUAD"]
    r = client.get("/api/genes/TP53")
    assert r.status_code == 200
    assert len(r.json()["cohorts"]) >= 4  # TP53 is shared across cohorts
    assert client.get("/api/genes/NOTAGENE").status_code == 404
    r = client.get("/api/genes", params={"q": "BRCA"})
    assert r.status_code == 200
    assert "BRCA1" in r.json()["genes"] and "BRCA2" in r.json()["genes"]


# ---------- training ----------

def test_train_returns_metrics_and_confusion_matrix():
    r = client.post("/api/train")
    assert r.status_code == 200
    body = r.json()
    assert body["trained"] is True
    assert body["n_samples"] == 720
    for name in ("logistic", "random_forest"):
        m = body["models"][name]
        for key in ("accuracy", "balanced_accuracy", "macro_f1"):
            assert 0.0 <= m[key] <= 1.0
        assert m["accuracy"] > 0.5  # synthetic signal is learnable
    cm = body["models"]["logistic"]["confusion_matrix"]
    assert len(cm) == 6 and all(len(row) == 6 for row in cm)
    assert sum(sum(row) for row in cm) == 720
    assert len(body["marker_genes"]["LUAD"]) == 8
    r = client.get("/api/model/status")
    assert r.json()["trained"] is True
    r = client.get("/api/model/metrics")
    assert r.status_code == 200


# ---------- prediction ----------

def _full_values():
    df = generate_dataset()
    row = df.iloc[0]
    return {g: float(row[g]) for g in GENES}


def test_predict_full_genes_sums_to_one():
    client.post("/api/train")
    r = client.post("/api/predict", json={"sample_id": "t1", "values": _full_values()})
    assert r.status_code == 200
    body = r.json()
    probs = body["probabilities"]
    assert set(probs.keys()) == set(COHORT_IDS)
    assert abs(sum(probs.values()) - 1.0) < 0.02
    assert 0.0 <= body["confidence"] <= 1.0
    assert len(body["top_genes"]) == 5


def test_predict_partial_genes_median_fill():
    client.post("/api/train")
    r = client.post("/api/predict", json={"values": {"EGFR": 9.5, "TP53": 8.0}})
    assert r.status_code == 200
    assert r.json()["predicted_cohort"] in COHORT_IDS
    assert len(r.json()["filled_genes"]) == len(GENES) - 2


def test_predict_unknown_gene_rejected():
    client.post("/api/train")
    r = client.post("/api/predict", json={"values": {"NOTAGENE": 5.0}})
    assert r.status_code == 400


def test_demo_predict():
    client.post("/api/train")
    r = client.post("/api/predict/demo", json={"cohort": "BRCA"})
    assert r.status_code == 200
    body = r.json()
    assert body["true_cohort"] == "BRCA"
    assert body["predicted_cohort"] in COHORT_IDS
    assert body["correct"] in (True, False)
    assert client.post("/api/predict/demo", json={"cohort": "XXXX"}).status_code == 404


# ---------- CSV upload ----------

def test_csv_upload_valid_and_invalid():
    client.post("/api/train")
    df = generate_dataset().head(3)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    r = client.post(
        "/api/predict/upload",
        files={"file": ("samples.csv", buf.getvalue(), "text/csv")},
    )
    assert r.status_code == 200
    assert r.json()["count"] == 3
    assert all(res["predicted_cohort"] in COHORT_IDS for res in r.json()["results"])
    # No gene columns at all -> 400
    bad = io.StringIO("foo,bar\n1,2\n")
    r = client.post(
        "/api/predict/upload",
        files={"file": ("bad.csv", bad.getvalue(), "text/csv")},
    )
    assert r.status_code == 400
    # Empty CSV -> 400
    empty = io.StringIO("sample,EGFR\n")
    r = client.post(
        "/api/predict/upload",
        files={"file": ("empty.csv", empty.getvalue(), "text/csv")},
    )
    assert r.status_code == 400


# ---------- subtypes, PCA, dataset, history ----------

def test_subtypes_discover_silhouette_range():
    client.post("/api/train")
    r = client.post("/api/subtypes/discover", json={"cohort": "LUAD"})
    assert r.status_code == 200
    body = r.json()
    assert -1.0 <= body["silhouette"] <= 1.0
    assert body["k"] in (2, 3, 4)
    assert sum(c["size"] for c in body["clusters"]) == 120
    assert all(c["top_genes"] for c in body["clusters"])
    assert client.post("/api/subtypes/discover", json={"cohort": "XXXX"}).status_code == 404


def test_pca_endpoint_returns_2d_coords():
    client.post("/api/train")
    r = client.get("/api/explore/pca", params={"limit": 50})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 50
    assert all(set(p.keys()) >= {"x", "y", "cohort", "sample"} for p in body["points"])
    assert len(body["explained_variance_ratio"]) == 2


def test_dataset_download_and_summary():
    r = client.get("/api/dataset/summary")
    assert r.status_code == 200
    assert r.json()["samples"] == 720
    assert r.json()["synthetic"] is True
    r = client.get("/api/dataset/download")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    df = pd.read_csv(io.StringIO(r.text))
    assert len(df) == 720
    assert set(df["cancer_type"].unique()) == set(COHORT_IDS)


def test_history_records_predictions():
    client.post("/api/train")
    client.post("/api/predict", json={"sample_id": "hist-1", "values": {"EGFR": 9.0}})
    r = client.get("/api/history")
    assert r.status_code == 200
    assert r.json()["count"] >= 1
    latest = r.json()["predictions"][0]
    assert latest["sample_id"] == "hist-1"
    assert latest["predicted_cohort"] in COHORT_IDS


def test_report_requires_training_and_returns_markdown():
    client.post("/api/train")
    r = client.post("/api/reports", json={"format": "markdown"})
    assert r.status_code == 200
    assert "OncoMap" in r.json()["content"]
    assert "Synthetic demo data" in r.json()["content"]
    r = client.post("/api/reports", json={"format": "json"})
    assert r.status_code == 200
    assert r.json()["models"]["logistic"]["accuracy"] > 0
