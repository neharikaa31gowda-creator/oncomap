# 🧬 OncoMap — TCGA Pan-Cancer Gene Expression Explorer

A complete, working TCGA pan-cancer gene-expression research application: an interactive anatomical
organ map, a curated gene-to-cohort mapper, a pan-cancer expression classifier
(Logistic Regression vs Random Forest, 5-fold cross-validated), explainable
predictions, KMeans subtype discovery, and a PCA explorer — all on a FastAPI
backend with a polished vanilla-JS frontend.

> **⚠ Research only — not a diagnostic tool.**
> All expression data in this project is **synthetic demo data** generated
> locally (seed 42). It is not real TCGA data, no patient data is involved,
> and no result here is clinical evidence or medical advice. Every metric
> reported is computed on that synthetic data and labelled as such.

## What it does

| View | Features |
| --- | --- |
| **Overview** | Interactive SVG anatomical body map — click a cohort to light up its organ; cohort cards with marker genes; dataset stats |
| **Gene Mapper** | Search any of the ~90 panel genes; curated gene → cohort associations with anatomical highlighting and role notes (e.g. `EGFR → LUAD`, `TP53 → 5 cohorts`) |
| **Classifier** | One-click training of Logistic Regression + Random Forest (200 trees); accuracy / balanced accuracy / macro-F1 cards; per-class precision/recall/F1; confusion-matrix heatmap; top marker genes per cohort (LR coefficients) and RF importances |
| **Predict** | Demo-sample generator per cohort, gene sliders for the top marker genes, CSV upload (one sample per row), probability bars for all 6 cohorts, confidence, top log-odds contributions explaining each prediction, nearest subtype cluster |
| **Subtypes** | Per-cohort KMeans discovery (k = 2–4, best silhouette), cluster sizes, per-cluster marker-gene profiles; PCA scatter (canvas) of all 720 samples coloured by cohort |
| **Dataset** | Summary stats, per-cohort counts, downloadable CSV of the synthetic expression matrix |

## The data (synthetic, honest)

- **6 TCGA cohorts** — BRCA (breast), KIRC (kidney clear-cell), COAD (colon),
  LUAD (lung adenocarcinoma), PRAD (prostate), SARC (sarcoma).
- **720 samples** — 120 per cohort, patient IDs like `TCGA-BR-0001` (invented).
- **~90 genes** — 24 curated marker genes
  (EGFR, KRAS, BRCA1/2, VHL, AR, TP53, …) plus ~66 additional realistic
  cancer/biology genes (MYC, CDKN2A, PTEN, SMAD4, …).
- Each cohort's marker genes are up-regulated (mean shift +1.2 to +1.8) so the
  classifier has real signal to learn; everything is seeded (`seed=42`) and
  reproducible. The UI and this README label the data **SYNTHETIC DEMO DATA**
  everywhere.

## Architecture

```
oncomap/
├── app/
│   ├── main.py        # FastAPI app: all /api/* endpoints + static frontend
│   ├── cohorts.py     # Cohort metadata + curated gene→cohort map
│   ├── genes.py       # ~90-gene panel + lookup/search
│   ├── synthetic.py   # Seeded synthetic TCGA-style expression generator
│   ├── models.py      # Pipelines, training, metrics, PCA, KMeans subtypes
│   └── database.py    # SQLite (training runs + prediction history)
├── frontend/          # index.html + styles.css + app.js (vanilla JS)
│   └── ...            # Anatomical SVG organ map
├── tests/test_oncomap.py
├── requirements.txt   # fastapi, uvicorn, sqlalchemy, scikit-learn, pandas, numpy, ...
├── Dockerfile
└── run.sh
```

**Training pipeline** (mirrors the original `src/train.py`, plus a RandomForest
comparison): `SimpleImputer(median) → VarianceThreshold → SelectKBest(f_classif, k≤60)
→ StandardScaler → LogisticRegression(max_iter=2500, class_weight=balanced)`.
Metrics come from stratified 5-fold cross-validated out-of-fold predictions;
both models are then refit on the full data for serving.

## Run it

```bash
./run.sh            # creates .venv, installs deps, serves on :8000
# or manually:
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000 — then **Classifier → Train both models**.

```bash
pytest -q           # 16 tests
```

Docker:

```bash
docker build -t oncomap . && docker run -p 8000:8000 oncomap
```

Deploy to Render (free, gives the app a public link):

1. Create a free account at https://render.com and connect your GitHub.
2. Dashboard → **New +** → **Blueprint** → pick the `oncomap` repo (uses `render.yaml`).
3. Render builds the Docker image and gives you a public URL like
   `https://oncomap.onrender.com`. Free services spin down after inactivity,
   so the first load after a while can take about a minute.

## API

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/health` | Service status + trained flag |
| GET | `/api/cohorts`, `/api/cohorts/{id}` | Cohort metadata |
| GET | `/api/genes?q=`, `/api/genes/{symbol}` | Gene search / detail (404 if unknown) |
| GET | `/api/dataset/summary`, `/api/dataset/download` | Synthetic dataset stats / CSV |
| POST | `/api/train` | Train LR + RF, store run + metrics |
| GET | `/api/model/status`, `/api/model/metrics` | Training state / metrics |
| POST | `/api/predict` | `{values: {gene: number}}` — median-fills missing genes |
| POST | `/api/predict/demo` | `{cohort}` — fresh synthetic sample, predicted |
| POST | `/api/predict/upload` | CSV, one sample per row |
| POST | `/api/subtypes/discover` | `{cohort, k?}` — KMeans subtypes + silhouette |
| GET | `/api/explore/pca?limit=` | 2D PCA coordinates coloured by cohort |
| GET | `/api/history` | Latest 50 predictions |
| POST | `/api/reports` | `{format: json\|markdown}` — report from latest run |

## Disclaimer

OncoMap is a software portfolio project for learning and demonstration. It is
not a medical device, does not diagnose or predict disease in any person, and
must not be used for clinical decisions.
