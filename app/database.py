"""SQLite storage for training runs and prediction history."""

import json
import os
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.environ.get(
    "ONCOMAP_DATABASE_URL", "sqlite:///./oncomap.db"
)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TrainingRun(Base):
    __tablename__ = "training_runs"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=_now)
    n_samples = Column(Integer)
    n_genes = Column(Integer)
    metrics_json = Column(Text)  # both models' metrics
    markers_json = Column(Text)  # per-cohort marker genes
    selected_genes_json = Column(Text)


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime, default=_now)
    sample_id = Column(String, default="")
    source = Column(String, default="manual")  # manual | demo | upload
    input_json = Column(Text)
    predicted_cohort = Column(String)
    confidence = Column(String)
    probabilities_json = Column(Text)
    top_genes_json = Column(Text)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def metrics_to_json(metrics: dict) -> str:
    return json.dumps(metrics)


def json_to_metrics(text: str) -> dict:
    return json.loads(text)
