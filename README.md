---
title: OncoMap
emoji: 🧬
colorFrom: purple
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# OncoMap

A small research app I built to explore cancer gene-expression data — the kind of data from TCGA, the big public cancer genomics project. You can click around an organ map, look up genes, train a classifier that guesses the cancer type from expression levels, and poke around for subtypes in the data.

It started as a way for me to actually learn this stuff hands-on instead of just reading about it: how expression data is structured, what a classifier really does with it, and where the "AI finds cancer" headlines get ahead of themselves.

> **Important: this is research-only, not a medical tool.** The data here is synthetic — I generated it myself (seed 42), it's not real patient data, and nothing in this app diagnoses anyone or says anything about real disease. All the numbers you see are computed on that made-up data, and the app says so wherever it shows them.

## What you can do in it

- **Overview** — an interactive body map. Click a cancer type and its organ lights up, with the key genes for that type listed next to it.
- **Gene Mapper** — search any of the ~90 genes in the panel and see which cancer types it's linked to, and what it does.
- **Classifier** — train two models (logistic regression and a random forest) on the expression data and compare them. You get accuracy, per-type precision/recall, a confusion matrix, and which genes mattered most.
- **Predict** — feed in a sample (generate a demo one, tweak gene values with sliders, or upload a CSV) and see the predicted cancer type with probabilities, plus which genes pushed the prediction that way.
- **Subtypes** — run KMeans clustering inside one cancer type to see if it splits into subgroups, and look at a PCA scatter of all 720 samples.
- **Dataset** — stats on the data and a download link for the whole synthetic expression matrix as a CSV.

## The data (made up, on purpose)

- 6 cancer types: BRCA (breast), KIRC (kidney), COAD (colon), LUAD (lung), PRAD (prostate), SARC (sarcoma).
- 720 samples, 120 per type, with invented patient IDs like `TCGA-BR-0001`.
- About 90 genes — 24 well-known markers (EGFR, KRAS, BRCA1/2, VHL, AR, TP53 and so on) plus ~66 other cancer-related genes.
- Each type's marker genes are shifted up a bit (mean +1.2 to +1.8), so there's real signal for the classifier to find. Everything is seeded, so if you regenerate it you get the same data back.

I used synthetic data deliberately: real TCGA data needs downloading and cleaning and comes with privacy and licensing baggage, and for learning the ML side, fake data with known ground truth is actually more useful — I know exactly what signal I put in, so I can check whether the model finds it.

## How it's built

FastAPI on the backend, SQLite for storing training runs and prediction history, scikit-learn for the models, and a plain HTML/CSS/JS frontend (no framework). The training pipeline is median imputation, then a variance filter, then SelectKBest, then scaling, then the classifier — logistic regression by default, with a random forest (200 trees) to compare against. Metrics come from stratified 5-fold cross-validation, and both models get refit on the full data for serving.

```
oncomap/
├── app/
│   ├── main.py        # FastAPI app: all /api/* endpoints + the frontend
│   ├── cohorts.py     # the 6 cancer types + gene-to-type map
│   ├── genes.py       # the ~90-gene panel + search
│   ├── synthetic.py   # the seeded synthetic data generator
│   ├── models.py      # training, metrics, PCA, KMeans subtypes
│   └── database.py    # SQLite (training runs + prediction history)
├── frontend/          # index.html, styles.css, app.js
├── tests/test_oncomap.py
├── requirements.txt
├── Dockerfile
└── run.sh
```

## Run it yourself

```bash
./run.sh            # sets up a venv, installs deps, serves on :8000
```

Or by hand:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open http://localhost:8000 and hit **Classifier → Train both models** first — nothing else works until a model is trained.

```bash
pytest -q           # 16 tests
```

Docker works too:

```bash
docker build -t oncomap . && docker run -p 8000:8000 oncomap
```

It's also deployed as a Hugging Face Space (Docker SDK, free tier) — see the live link on my portfolio. One thing to know if you deploy it yourself: the container listens on port 7860 by default there, since that's what Spaces expects.

## API, briefly

- `GET /api/health` — is the service up, and is a model trained?
- `GET /api/cohorts`, `/api/cohorts/{id}` — cancer type info
- `GET /api/genes?q=`, `/api/genes/{symbol}` — search a gene, or get its details
- `GET /api/dataset/summary`, `/api/dataset/download` — stats, or the full CSV
- `POST /api/train` — train both models
- `GET /api/model/status`, `/api/model/metrics` — training state and results
- `POST /api/predict` — send `{values: {gene: number}}`, missing genes get filled with the median
- `POST /api/predict/demo` — get a fresh synthetic sample and its prediction
- `POST /api/predict/upload` — predict a whole CSV, one sample per row
- `POST /api/subtypes/discover` — KMeans subtypes for one cancer type
- `GET /api/explore/pca?limit=` — PCA coordinates for the scatter plot
- `GET /api/history` — your last 50 predictions
- `POST /api/reports` — a JSON or Markdown report of the latest training run

## A note on what this isn't

This is a portfolio project I made to learn and to show my work. It's not a medical device, it doesn't diagnose or predict disease in any real person, and it shouldn't be used for any clinical decision.
