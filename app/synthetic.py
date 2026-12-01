"""Seeded synthetic TCGA-style gene-expression generator.

This produces DEMO DATA ONLY. It mimics the shape of a TCGA expression
matrix (one sample per row, log2-style expression per gene, a cancer-type
label) so the classifier, subtype discovery and visualisations can be
exercised end to end — but the values are drawn from a random distribution
with cohort-specific marker shifts, not from any real patient or tumour.
Nothing in this project is real TCGA data and no result should be read as
clinical evidence.
"""

import numpy as np
import pandas as pd

from app.cohorts import COHORT_BY_ID, COHORT_IDS
from app.genes import GENES

SEED = 42
SAMPLES_PER_COHORT = 120
N_COHORTS = len(COHORT_IDS)

# TCGA-style tissue-source-site codes used in the synthetic patient IDs.
SITE_CODES = {
    "BRCA": "BR",
    "KIRC": "KI",
    "COAD": "CO",
    "LUAD": "LU",
    "PRAD": "PR",
    "SARC": "SA",
}

# Baseline log2-style expression per gene (shared across cohorts).
_BASE_MEAN = 6.0
_BASE_SD = 1.2


def _marker_shifts(rng: np.random.Generator) -> dict[str, dict[str, float]]:
    """Per-cohort marker-gene mean shifts (+1.2 to +1.8 for own markers)."""
    shifts: dict[str, dict[str, float]] = {}
    for cohort_id in COHORT_IDS:
        markers = COHORT_BY_ID[cohort_id]["markers"]
        shifts[cohort_id] = {
            gene: float(rng.uniform(1.2, 1.8)) for gene in markers
        }
    return shifts


def generate_dataset(seed: int = SEED) -> pd.DataFrame:
    """Deterministic synthetic expression matrix: 720 samples x ~90 genes."""
    rng = np.random.default_rng(seed)
    shifts = _marker_shifts(rng)
    # Small per-gene baseline variation so genes are not identical.
    gene_baseline = {
        gene: float(rng.normal(_BASE_MEAN, 0.6)) for gene in GENES
    }
    gene_sd = {gene: float(rng.uniform(0.8, 1.4)) for gene in GENES}

    rows: list[dict] = []
    for cohort_id in COHORT_IDS:
        code = SITE_CODES[cohort_id]
        cohort_shifts = shifts[cohort_id]
        for i in range(1, SAMPLES_PER_COHORT + 1):
            sample_id = f"TCGA-{code}-{i:04d}"
            row: dict = {"sample": sample_id, "cancer_type": cohort_id}
            for gene in GENES:
                shift = cohort_shifts.get(gene, 0.0)
                # TP53 is a shared pan-cancer signal: modest lift everywhere.
                if gene == "TP53":
                    shift += 0.4
                row[gene] = float(
                    rng.normal(gene_baseline[gene] + shift, gene_sd[gene])
                )
            rows.append(row)
    df = pd.DataFrame(rows)
    return df[["sample", "cancer_type"] + GENES]


def generate_sample(cohort_id: str, seed: int | None = None) -> dict:
    """Generate one fresh synthetic sample from a cohort (demo predictions)."""
    cohort_id = cohort_id.upper()
    if cohort_id not in COHORT_BY_ID:
        raise ValueError(f"Unknown cohort: {cohort_id}")
    rng = np.random.default_rng(seed)
    shifts = _marker_shifts(rng)
    gene_baseline = {
        gene: float(rng.normal(_BASE_MEAN, 0.6)) for gene in GENES
    }
    gene_sd = {gene: float(rng.uniform(0.8, 1.4)) for gene in GENES}
    cohort_shifts = shifts[cohort_id]
    values: dict[str, float] = {}
    for gene in GENES:
        shift = cohort_shifts.get(gene, 0.0)
        if gene == "TP53":
            shift += 0.4
        values[gene] = float(
            rng.normal(gene_baseline[gene] + shift, gene_sd[gene])
        )
    return {"sample": f"TCGA-{SITE_CODES[cohort_id]}-DEMO", "cancer_type": cohort_id, "values": values}


def dataset_summary(df: pd.DataFrame) -> dict:
    counts = df["cancer_type"].value_counts().to_dict()
    return {
        "samples": int(len(df)),
        "genes": len(GENES),
        "cohorts": COHORT_IDS,
        "samples_per_cohort": {c: int(counts.get(c, 0)) for c in COHORT_IDS},
        "synthetic": True,
        "seed": SEED,
        "note": "Synthetic demo data — not real TCGA measurements.",
    }
