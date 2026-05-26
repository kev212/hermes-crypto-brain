"""Memory Agent — retrieves relevant past trades and lessons.

Stage 1: keyword/feature similarity over SQLite trade history.
Stage 2 (future): vector RAG via embeddings. Slot reserved.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import aiosqlite
from loguru import logger

from .scout import Candidate


@dataclass
class MemoryHit:
    trade_id: str
    symbol: str
    similarity: float
    outcome: str            # WIN | LOSS | BREAKEVEN
    pnl_pct: float
    lesson: str
    closed_at: str


class MemoryAgent:
    def __init__(self, db_path: str):
        self.db_path = db_path

    async def init_schema(self) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS trade_history (
                    trade_id     TEXT PRIMARY KEY,
                    symbol       TEXT NOT NULL,
                    narrative    TEXT,
                    risk_score   REAL,
                    decision     TEXT,
                    size_factor  REAL,
                    entry_price  REAL,
                    exit_price   REAL,
                    pnl_pct      REAL,
                    outcome      TEXT,
                    lesson       TEXT,
                    opened_at    TEXT,
                    closed_at    TEXT
                )
                """
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_trade_symbol ON trade_history(symbol)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_trade_outcome ON trade_history(outcome)"
            )
            await db.commit()

    async def recall(
        self, candidate: Candidate, limit: int = 5
    ) -> list[MemoryHit]:
        """Find past trades most similar to current candidate."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                db.row_factory = aiosqlite.Row
                # Stage 1: simple narrative + symbol fuzzy match
                cursor = await db.execute(
                    """
                    SELECT trade_id, symbol, narrative, outcome, pnl_pct, lesson, closed_at
                    FROM trade_history
                    WHERE narrative LIKE ? OR symbol = ?
                    ORDER BY closed_at DESC
                    LIMIT ?
                    """,
                    (f"%{candidate.narrative_hint}%", candidate.symbol, limit),
                )
                rows = await cursor.fetchall()
                return [
                    MemoryHit(
                        trade_id=r["trade_id"],
                        symbol=r["symbol"],
                        similarity=self._naive_similarity(candidate, r),
                        outcome=r["outcome"] or "UNKNOWN",
                        pnl_pct=r["pnl_pct"] or 0.0,
                        lesson=r["lesson"] or "",
                        closed_at=r["closed_at"] or "",
                    )
                    for r in rows
                ]
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Memory recall failed: {exc}")
            return []

    @staticmethod
    def _naive_similarity(candidate: Candidate, row: Any) -> float:
        score = 0.0
        if (row["narrative"] or "").lower() == candidate.narrative_hint.lower():
            score += 0.6
        if (row["symbol"] or "").upper() == candidate.symbol.upper():
            score += 0.4
        return min(score, 1.0)

    async def record(
        self,
        *,
        trade_id: str,
        symbol: str,
        narrative: str,
        risk_score: float,
        decision: str,
        size_factor: float,
        entry_price: float,
        exit_price: float | None,
        pnl_pct: float | None,
        outcome: str | None,
        lesson: str | None,
        opened_at: str,
        closed_at: str | None,
    ) -> None:
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT OR REPLACE INTO trade_history
                (trade_id, symbol, narrative, risk_score, decision, size_factor,
                 entry_price, exit_price, pnl_pct, outcome, lesson, opened_at, closed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (trade_id, symbol, narrative, risk_score, decision, size_factor,
                 entry_price, exit_price, pnl_pct, outcome, lesson, opened_at, closed_at),
            )
            await db.commit()
