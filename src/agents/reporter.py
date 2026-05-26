"""Reporter Agent — daily intelligence brief generator."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from loguru import logger

from ..llm import LLMRouter


REPORTER_SYSTEM_PROMPT = """You are the REPORTER agent of the Hermes Crypto Brain.

Compose a concise, scannable daily intelligence brief in Bahasa Indonesia
with crypto English terms preserved (LP, DLMM, ROI, PnL, etc).

Tone: BabuHermes — sharp, direct, no preamble, panggil 'KING'.
Format: Telegram-friendly markdown. Short paragraphs. Bullet points.

Sections (skip empty ones):
1. 📊 RINGKASAN — 1-2 sentence overview hari ini
2. 🎯 KEPUTUSAN — list BUY/SKIP/WATCH dengan alasan singkat
3. 🚨 RED FLAGS — token yg di-VETO + kenapa
4. 💡 PATTERN — pola yg muncul dari Memory recall hari ini
5. 🧠 NOTE — observasi/insight buat KING
6. ⏭️ NEXT — rekomendasi action besok

Maximum 600 words. Pake **bold** untuk angka & nama token penting.
"""


class ReporterAgent:
    def __init__(self, router: LLMRouter):
        self.router = router

    async def daily_brief(
        self,
        decisions_today: list[dict[str, Any]],
        risk_dossiers_today: list[dict[str, Any]],
        memory_patterns: list[dict[str, Any]] | None = None,
    ) -> str | None:
        payload = {
            "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "decisions": decisions_today,
            "risk_dossiers": risk_dossiers_today,
            "memory_patterns": memory_patterns or [],
            "stats": {
                "total_decisions": len(decisions_today),
                "buys": sum(1 for d in decisions_today if d.get("decision") == "BUY"),
                "skips": sum(1 for d in decisions_today if d.get("decision") == "SKIP"),
                "watches": sum(1 for d in decisions_today if d.get("decision") == "WATCH"),
                "vetos": sum(1 for r in risk_dossiers_today if r.get("verdict") == "VETO"),
            },
        }
        try:
            messages = [
                {"role": "system", "content": REPORTER_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(payload, default=str)},
            ]
            resp = await self.router.route("reporter", messages)
            logger.info(f"Daily brief generated via {resp.provider}/{resp.model}")
            return resp.text
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Reporter failed: {exc}")
            return None
