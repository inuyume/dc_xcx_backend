from __future__ import annotations

import sqlite3
from pathlib import Path

from flask import current_app, g


SCHEMA = """
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    respondent_name TEXT,
    school_name TEXT,
    class_name TEXT,
    gender TEXT,
    age INTEGER,
    source TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS submission_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    scenario_id INTEGER NOT NULL,
    scenario_name TEXT NOT NULL,
    dimension_type TEXT NOT NULL,
    dimension_name TEXT NOT NULL,
    interest_type TEXT,
    answer TEXT NOT NULL,
    score INTEGER NOT NULL,
    FOREIGN KEY (submission_id) REFERENCES submissions (id)
);

CREATE TABLE IF NOT EXISTS submission_results (
    submission_id INTEGER PRIMARY KEY,
    total_score INTEGER NOT NULL,
    overall_level TEXT NOT NULL,
    overall_desc TEXT NOT NULL,
    psychological_score INTEGER NOT NULL,
    psychological_level TEXT NOT NULL,
    psychological_desc TEXT NOT NULL,
    academic_score INTEGER NOT NULL,
    academic_level TEXT NOT NULL,
    academic_desc TEXT NOT NULL,
    interest_career_score INTEGER NOT NULL,
    emotion_alert INTEGER NOT NULL DEFAULT 0,
    core_interests TEXT NOT NULL,
    scenario_scores TEXT NOT NULL,
    advices TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (submission_id) REFERENCES submissions (id)
);
"""


def _resolve_database_path() -> Path:
    configured = current_app.config["DATABASE"]
    path = Path(configured)
    if path.is_absolute():
        return path
    return Path(current_app.root_path).parent / path


def ensure_instance_folders(app) -> None:
    db_path = Path(app.root_path).parent / app.config["DATABASE"]
    db_path.parent.mkdir(parents=True, exist_ok=True)


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = _resolve_database_path()
        g.db = sqlite3.connect(db_path)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_error=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def init_app(_app) -> None:
    return None
