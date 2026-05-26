"""Scout Agent — ingests raw signals from the bot stack.

Lightweight preprocessing: dedup, normalize, enrich with on-chain
metadata before forwarding to Risk Agent. Uses fast/cheap model.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from loguru import logger

from ..llm import LLMRouter


SCOUT_SYSTEM_PROMPT = """You are the SCOUT agent of the Hermes Crypto Brain.

Your job: convert raw bot signals into a normalized candidate envelope
ready for deep analysis. Be fast and concise. Never invent data.

Input: raw signal payload from a trading bot (LP candidate, sniper hit,
spread observation).

Output: JSON object with these fields ONLY:
{
  "candidate_id":   "<token_addr_or_pool_addr>",
  "source":         "meteora_lp | charon | delta_farmer",
  "symbol":         "<token symbol>",
  "narrative_hint": "<1-line theme: meme / DeFi / AI / RWA / unknown>",
  "urgency":        "low | medium | high",
  "needs_deep_risk": true | false,
  "raw":            <pass-through original payload>
}

Set needs_deep_risk=true when signal is novel, high-urgency, or has
red flags worth a long-chain reasoning pass. Set false for obvious
skips.

Return ONLY the JSON object, no prose.
"""


@dataclass
class Candidate:
    candidate_id: str
    source: str
    symbol: str
    narrative_hint: str
    urgency: str
    needs_deep_risk: bool
    raw: dict[str, Any]
    seen_at: str


class ScoutAgent:
    def __init__(self, router: LLMRouter):
        self.router = router

    async def process(self, raw_signal: dict[str, Any]) -> Candidate | None:
        """Normalize a raw bot signal into a Candidate envelope."""
        try:
            messages = [
                {"role": "system", "content": SCOUT_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(raw_signal, default=str)},
            ]
            resp = await self.router.route("scout", messages, json_mode=True)
            data = json.loads(resp.text)
            data["seen_at"] = datetime.now(timezone.utc).isoformat()
            return Candidate(**data)
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Scout failed on signal: {exc}")
            return None

    @staticmethod
    def to_dict(c: Candidate) -> dict[str, Any]:
        return asdict(c)
