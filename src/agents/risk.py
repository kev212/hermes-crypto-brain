"""Risk Agent — deep token analysis with long-chain reasoning.

This is the primary consumer of premium reasoning tokens. Per token
candidate it produces a structured risk dossier covering narrative,
holder concentration, dev wallet behavior, social sentiment, and
red flags. Output is consumed by the Signal Agent.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from loguru import logger

from ..llm import LLMRouter
from .scout import Candidate


RISK_SYSTEM_PROMPT = """You are the RISK agent of the Hermes Crypto Brain.

You perform deep, long-chain analysis of a single crypto token candidate.
Reason carefully across multiple axes before concluding. The Signal
Agent will fuse your output with Memory recall and decide whether to
trade. Be honest about uncertainty.

Reason across these axes (think step by step internally, but emit only
the final structured JSON):

1. NARRATIVE — what story is this token telling? Is it riding a
   credible meme/sector wave or astroturfed?
2. HOLDER STRUCTURE — concentration, sniper presence, top wallet
   overlap with known scam clusters.
3. DEV BEHAVIOR — historical wallet patterns, prior rug history,
   token unlock schedule, mint authority.
4. SOCIAL — Twitter/Telegram engagement quality vs bot inflation.
5. ON-CHAIN HEALTH — liquidity depth, fee accrual, holder growth
   trajectory.
6. RED FLAGS — explicit list of dealbreakers detected.

Output ONLY this JSON structure:

{
  "candidate_id":      "<from input>",
  "risk_score":        <0.0 - 1.0, higher = riskier>,
  "confidence":        <0.0 - 1.0, your confidence in this assessment>,
  "narrative":         "<1-2 sentence summary>",
  "axes": {
    "narrative":       "<finding>",
    "holders":         "<finding>",
    "dev_behavior":    "<finding>",
    "social":          "<finding>",
    "onchain_health":  "<finding>"
  },
  "red_flags":         ["<flag 1>", "<flag 2>"],
  "verdict":           "PASS | CAUTION | VETO",
  "reasoning_summary": "<3-4 sentence rationale>"
}

PASS = safe enough to forward to Signal Agent.
CAUTION = forward but flag for human attention.
VETO = block immediately, do not trade under any circumstance.
"""


@dataclass
class RiskDossier:
    candidate_id: str
    risk_score: float
    confidence: float
    narrative: str
    axes: dict[str, str]
    red_flags: list[str]
    verdict: str
    reasoning_summary: str
    assessed_at: str
    model_used: str
    provider_used: str
    input_tokens: int
    output_tokens: int


class RiskAgent:
    def __init__(self, router: LLMRouter):
        self.router = router

    async def assess(
        self,
        candidate: Candidate,
        enrichment: dict[str, Any] | None = None,
    ) -> RiskDossier | None:
        """Produce a deep risk dossier for a candidate."""
        if not candidate.needs_deep_risk:
            logger.debug(
                f"Candidate {candidate.candidate_id} flagged shallow; skipping deep risk"
            )
            return None

        payload = {
            "candidate": {
                "id": candidate.candidate_id,
                "source": candidate.source,
                "symbol": candidate.symbol,
                "narrative_hint": candidate.narrative_hint,
                "urgency": candidate.urgency,
                "raw": candidate.raw,
            },
            "enrichment": enrichment or {},
        }

        try:
            messages = [
                {"role": "system", "content": RISK_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(payload, default=str)},
            ]
            resp = await self.router.route("risk", messages, json_mode=True)
            data = json.loads(resp.text)

            dossier = RiskDossier(
                candidate_id=data["candidate_id"],
                risk_score=float(data["risk_score"]),
                confidence=float(data["confidence"]),
                narrative=data["narrative"],
                axes=data["axes"],
                red_flags=data.get("red_flags", []),
                verdict=data["verdict"],
                reasoning_summary=data["reasoning_summary"],
                assessed_at=datetime.now(timezone.utc).isoformat(),
                model_used=resp.model,
                provider_used=resp.provider,
                input_tokens=resp.input_tokens,
                output_tokens=resp.output_tokens,
            )
            logger.info(
                f"Risk dossier {candidate.symbol}: verdict={dossier.verdict} "
                f"score={dossier.risk_score:.2f} via {dossier.provider_used}"
            )
            return dossier
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Risk assessment failed for {candidate.symbol}: {exc}")
            return None

    @staticmethod
    def to_dict(d: RiskDossier) -> dict[str, Any]:
        return asdict(d)
