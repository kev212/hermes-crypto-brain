"""Signal Agent — fuses Scout + Risk + Memory into actionable decision."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from loguru import logger

from ..llm import LLMRouter
from .risk import RiskDossier
from .scout import Candidate


SIGNAL_SYSTEM_PROMPT = """You are the SIGNAL agent of the Hermes Crypto Brain.

Inputs:
- Scout candidate envelope
- Risk dossier (deep analysis)
- Memory recall (relevant past trades + lessons)

Job: emit a single decision with explicit reasoning. Optimize for
risk-adjusted return, not raw upside. Memory matches that resemble
past losers should significantly down-weight enthusiasm.

Output ONLY this JSON:

{
  "candidate_id":   "<id>",
  "decision":       "BUY | SKIP | WATCH",
  "confidence":     <0.0-1.0>,
  "size_factor":    <0.0-1.0>,
  "rationale":      "<2-3 sentence explanation>",
  "memory_weight":  "<how strongly past trades influenced this>",
  "exit_plan":      "<TP/SL or condition for exit, even rough>"
}

Rules:
- If risk verdict is VETO -> always SKIP, confidence 1.0
- If memory has >=2 similar losers -> SKIP unless strong narrative override
- size_factor 0.0 means SKIP, 1.0 means full position
- WATCH means skip now but flag for re-eval next cycle
"""


@dataclass
class SignalDecision:
    candidate_id: str
    decision: str
    confidence: float
    size_factor: float
    rationale: str
    memory_weight: str
    exit_plan: str
    decided_at: str
    model_used: str
    provider_used: str


class SignalAgent:
    def __init__(self, router: LLMRouter):
        self.router = router

    async def decide(
        self,
        candidate: Candidate,
        risk: RiskDossier | None,
        memory_recall: list[dict[str, Any]] | None = None,
    ) -> SignalDecision | None:
        # Hard veto bypass — no LLM needed
        if risk and risk.verdict == "VETO":
            return SignalDecision(
                candidate_id=candidate.candidate_id,
                decision="SKIP",
                confidence=1.0,
                size_factor=0.0,
                rationale=f"Risk Agent vetoed: {risk.reasoning_summary[:120]}",
                memory_weight="not_applicable",
                exit_plan="n/a",
                decided_at=datetime.now(timezone.utc).isoformat(),
                model_used="rule_engine",
                provider_used="local",
            )

        payload = {
            "candidate": {
                "id": candidate.candidate_id,
                "symbol": candidate.symbol,
                "narrative_hint": candidate.narrative_hint,
                "urgency": candidate.urgency,
            },
            "risk_dossier": (
                {
                    "verdict": risk.verdict,
                    "risk_score": risk.risk_score,
                    "confidence": risk.confidence,
                    "narrative": risk.narrative,
                    "red_flags": risk.red_flags,
                    "reasoning_summary": risk.reasoning_summary,
                }
                if risk
                else None
            ),
            "memory_recall": memory_recall or [],
        }

        try:
            messages = [
                {"role": "system", "content": SIGNAL_SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(payload, default=str)},
            ]
            resp = await self.router.route("signal", messages, json_mode=True)
            data = json.loads(resp.text)

            decision = SignalDecision(
                candidate_id=data["candidate_id"],
                decision=data["decision"],
                confidence=float(data["confidence"]),
                size_factor=float(data["size_factor"]),
                rationale=data["rationale"],
                memory_weight=data.get("memory_weight", "none"),
                exit_plan=data.get("exit_plan", "n/a"),
                decided_at=datetime.now(timezone.utc).isoformat(),
                model_used=resp.model,
                provider_used=resp.provider,
            )
            logger.info(
                f"Signal {candidate.symbol}: {decision.decision} "
                f"conf={decision.confidence:.2f} size={decision.size_factor:.2f}"
            )
            return decision
        except Exception as exc:  # noqa: BLE001
            logger.error(f"Signal decision failed for {candidate.symbol}: {exc}")
            return None

    @staticmethod
    def to_dict(d: SignalDecision) -> dict[str, Any]:
        return asdict(d)
