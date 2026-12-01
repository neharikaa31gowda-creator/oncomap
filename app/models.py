"""Training pipeline for OncoMap.

Mirrors the original OncoMap training setup (median imputation, variance
filter, SelectKBest f_classif, scaling, LogisticRegression with
class_weight="balanced") and adds a RandomForest comparison, stratified
5-fold cross-validated metrics, a 2-component PCA for the scatter view, and
per-cohort KMeans subtype discovery.
"""

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    silhouette_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.cohorts import COHORT_IDS
from app.genes import GENES

SELECT_K = 60
CV_FOLDS = 5


def build_pipeline(model: str = "logistic") -> Pipeline:
    """Original OncoMap pipeline, with a selectable final estimator."""
    if model == "random_forest":
        clf = RandomForestClassifier(
            n_estimators=200, random_state=42, n_jobs=-1, class_weight="balanced"
        )
    else:
        clf = LogisticRegression(max_iter=2500, class_weight="balanced")
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("variance", VarianceThreshold()),
            ("select", SelectKBest(f_classif, k=min(SELECT_K, len(GENES)))),
            ("scale", StandardScaler()),
            ("classifier", clf),
        ]
    )


def selected_feature_names(pipeline: Pipeline) -> list[str]:
    """Gene names that survived variance filtering + SelectKBest, in order."""
    var_mask = pipeline.named_steps["variance"].get_support()
    after_var = [g for g, keep in zip(GENES, var_mask) if keep]
    sel_mask = pipeline.named_steps["select"].get_support()
    return [g for g, keep in zip(after_var, sel_mask) if keep]


def _metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=COHORT_IDS, zero_division=0
    )
    per_class = {
        cohort: {
            "precision": round(float(precision[i]), 4),
            "recall": round(float(recall[i]), 4),
            "f1": round(float(f1[i]), 4),
        }
        for i, cohort in enumerate(COHORT_IDS)
    }
    cm = confusion_matrix(y_true, y_pred, labels=COHORT_IDS)
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro")), 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
        "confusion_labels": COHORT_IDS,
    }


def train_models(df: pd.DataFrame) -> dict:
    """Train LogisticRegression + RandomForest with 5-fold CV metrics.

    Out-of-fold predictions give honest cross-validated metrics; both models
    are then refit on the full data for serving predictions.
    """
    X = df[GENES].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    y = df["cancer_type"].astype(str).values
    medians = X.median(numeric_only=True).to_dict()
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=42)

    result: dict = {
        "n_samples": int(len(df)),
        "n_genes": len(GENES),
        "cohorts": COHORT_IDS,
        "cv_folds": CV_FOLDS,
        "models": {},
    }
    fitted: dict = {}
    for name in ("logistic", "random_forest"):
        pipe = build_pipeline(name)
        oof = cross_val_predict(pipe, X, y, cv=cv)
        metrics = _metrics(y, oof)
        pipe.fit(X, y)
        fitted[name] = pipe
        result["models"][name] = metrics

    # Feature space after selection (from the logistic pipeline).
    lr = fitted["logistic"]
    selected = selected_feature_names(lr)
    X_selected = lr[:-1].transform(X)  # imputer -> variance -> select -> scale

    # Marker-gene ranking per cohort from LogisticRegression coefficients.
    coefs = lr.named_steps["classifier"].coef_  # (n_classes, n_selected)
    classes = list(lr.named_steps["classifier"].classes_)
    marker_genes: dict[str, list[dict]] = {}
    for i, cohort in enumerate(classes):
        order = np.argsort(coefs[i])[::-1][:8]
        marker_genes[cohort] = [
            {"gene": selected[j], "weight": round(float(coefs[i][j]), 4)}
            for j in order
        ]
    # Global RandomForest importances.
    rf = fitted["random_forest"]
    importances = rf.named_steps["classifier"].feature_importances_
    rf_selected = selected_feature_names(rf)
    order = np.argsort(importances)[::-1][:10]
    result["random_forest_top_genes"] = [
        {"gene": rf_selected[j], "importance": round(float(importances[j]), 4)}
        for j in order
    ]
    result["marker_genes"] = marker_genes
    result["selected_genes"] = selected

    # PCA (2 components) on the scaled, selected feature space.
    pca = PCA(n_components=2, random_state=42)
    coords = pca.fit_transform(X_selected)
    result["pca"] = {
        "explained_variance_ratio": [round(float(v), 4) for v in pca.explained_variance_ratio_],
        "coords": coords.tolist(),
        "cohorts": y.tolist(),
        "samples": df["sample"].tolist(),
    }
    result["_fitted"] = fitted
    result["_medians"] = medians
    result["_pca_model"] = pca
    result["_X_selected"] = X_selected
    result["_y"] = y
    return result


def predict_with_contributions(bundle: dict, values: dict[str, float]) -> dict:
    """Predict a cohort from a (possibly partial) gene-value dict.

    Missing genes are filled with training medians. Returns the predicted
    cohort, probabilities for all six cohorts, confidence, and the top 5
    contributing genes (log-odds contributions from the logistic model).
    """
    lr = bundle["fitted"]["logistic"]
    medians = bundle["medians"]
    selected = bundle["selected_genes"]
    classes = list(lr.named_steps["classifier"].classes_)

    row = pd.DataFrame(
        [{gene: float(values.get(gene, medians[gene])) for gene in GENES}]
    )
    proba = lr.predict_proba(row)[0]
    pred_idx = int(np.argmax(proba))
    predicted = classes[pred_idx]

    # Log-odds contributions: coef * scaled feature value, per selected gene.
    scaled = lr[:-1].transform(row)[0]
    coefs = lr.named_steps["classifier"].coef_[pred_idx]
    contributions = [
        {
            "gene": gene,
            "contribution": round(float(coefs[i] * scaled[i]), 4),
        }
        for i, gene in enumerate(selected)
    ]
    contributions.sort(key=lambda c: abs(c["contribution"]), reverse=True)

    return {
        "predicted_cohort": predicted,
        "probabilities": {
            cohort: round(float(proba[classes.index(cohort)]), 4)
            for cohort in COHORT_IDS
        },
        "confidence": round(float(proba[pred_idx]), 4),
        "top_genes": contributions[:5],
        "filled_genes": sorted(set(GENES) - set(values.keys())),
    }


def discover_subtypes(
    df: pd.DataFrame, pca_coords: np.ndarray, cohort_id: str, k: int | None = None
) -> dict:
    """KMeans subtype discovery within one cohort (PCA space).

    Tries k=2..4 and keeps the best silhouette score unless k is given.
    Returns cluster sizes, centres, silhouette, and per-cluster top marker
    genes (mean expression vs the cohort mean).
    """
    cohort_id = cohort_id.upper()
    mask = df["cancer_type"].astype(str).values == cohort_id
    if mask.sum() < 20:
        raise ValueError(f"Cohort {cohort_id} has fewer than 20 samples.")
    X_cohort = pca_coords[mask]
    samples = df.loc[mask, "sample"].tolist()
    expr = df.loc[mask, GENES]

    ks = [k] if k is not None else [2, 3, 4]
    best: dict | None = None
    for cand in ks:
        if cand >= len(X_cohort):
            continue
        km = KMeans(n_clusters=cand, random_state=42, n_init=10)
        labels = km.fit_predict(X_cohort)
        if len(set(labels.tolist())) < 2:
            continue
        sil = float(silhouette_score(X_cohort, labels))
        if best is None or sil > best["silhouette"]:
            best = {"k": cand, "labels": labels, "centres": km.cluster_centers_, "silhouette": sil}
    if best is None:
        raise ValueError(f"Could not find subtypes for {cohort_id}.")

    labels = best["labels"]
    overall_mean = expr.mean()
    clusters = []
    for c in range(best["k"]):
        idx = labels == c
        size = int(idx.sum())
        cluster_mean = expr[idx].mean()
        diff = (cluster_mean - overall_mean).sort_values(ascending=False)
        top_genes = [
            {"gene": gene, "mean_diff": round(float(diff[gene]), 3)}
            for gene in diff.index[:5]
        ]
        clusters.append(
            {
                "cluster": c,
                "size": size,
                "centre": [round(float(v), 3) for v in best["centres"][c]],
                "top_genes": top_genes,
                "samples": [s for s, keep in zip(samples, idx) if keep][:10],
            }
        )
    return {
        "cohort": cohort_id,
        "k": best["k"],
        "silhouette": round(best["silhouette"], 4),
        "n_samples": int(mask.sum()),
        "clusters": clusters,
    }
