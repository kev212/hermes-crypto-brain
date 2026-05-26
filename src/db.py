"""SQLite persistence — decisions, dossiers, brain state."""

from __future__ import annotations

import aiosqlite
from loguru import logger


SCHEMA = """
CREATE TABLE IF NOT EXISTS candidates (
    candidate_id   TEXT PRIMARY KEY,
    source         TEXT,
    symbol         TEXT,
    narrative_hint TEXT,
    urgency        TEXT,
    needs_deep     INTEGER,
    raw_json       TEXT,
    seen_at        TEXT
);

CREATE TABLE IF NOT EXISTS risk_dossiers (
    candidate_id   TEXT,
    risk_score     REAL,
    confidence     REAL,
    verdict        TEXT,
    narrative      TEXT,
    axes_json      TEXT,
    red_flags_json TEXT,
    summary        TEXT,
    model          TEXT,
    provider       TEXT,
    in_tokens      INTEGER,
    out_tokens     INTEGER,
    assessed_at    TEXT,
    PRIMARY KEY (candidate_id, assessed_at)
);

CREATE TABLE IF NOT EXISTS decisions (
    candidate_id  TEXT,
    decision      TEXT,
    confidence    REAL,
    size_factor   REAL,
    rationale     TEXT,
    memory_weight TEXT,
    exit_plan     TEXT,
    model         TEXT,
    provider      TEXT,
    decided_at    TEXT,
    PRIMARY KEY (candidate_id, decided_at)
);

CREATE INDEX IF NOT EXISTS idx_decisions_decided_at ON decisions(decided_at);
CREATE INDEX IF NOT EXISTS idx_dossier_assessed_at ON risk_dossiers(assessed_at);
"""


async def init_db(path: str) -> None:
    async with aiosqlite.connect(path) as db:
        await db.executescript(SCHEMA)
        await db.commit()
    logger.info(f"DB initialized at {path}")


async def save_candidate(path: str, c: dict) -> None:
    import json
    async with aiosqlite.connect(path) as db:
        await db.execute(
            "INSERT OR REPLACE INTO candidates VALUES (?,?,?,?,?,?,?,?)",
            (c["candidate_id"], c["source"], c["symbol"], c["narrative_hint"],
             c["urgency"], int(c["needs_deep_risk"]), json.dumps(c.get("raw", {})),
             c["seen_at"]),
        )
        await db.commit()


async def save_dossier(path: str, d: dict) -> None:
    import json
    async with aiosqlite.connect(path) as db:
        await db.execute(
            "INSERT OR REPLACE INTO risk_dossiers VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (d["candidate_id"], d["risk_score"], d["confidence"], d["verdict"],
             d["narrative"], json.dumps(d["axes"]), json.dumps(d["red_flags"]),
             d["reasoning_summary"], d["model_used"], d["provider_used"],
             d["input_tokens"], d["output_tokens"], d["assessed_at"]),
        )
        await db.commit()


async def save_decision(path: str, d: dict) -> None:
    async with aiosqlite.connect(path) as db:
        await db.execute(
            "INSERT OR REPLACE INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?)",
            (d["candidate_id"], d["decision"], d["confidence"], d["size_factor"],
             d["rationale"], d["memory_weight"], d["exit_plan"],
             d["model_used"], d["provider_used"], d["decided_at"]),
        )
        await db.commit()
