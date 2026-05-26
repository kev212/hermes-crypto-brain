"""Demo script — feeds a synthetic Meteora LP signal through the pipeline.

Run with:
    python -m examples.run_demo

Requires at least one provider's API key in .env. If no provider keys
are configured, the run will exit gracefully after Scout.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.orchestrator import Brain  # noqa: E402
from src.utils import load_config  # noqa: E402


SYNTHETIC_SIGNAL = {
    "source": "meteora_lp",
    "pool_address": "GqzN5xX1zR9wK3aP4tH7vC2sM6nLqYxBjUcVrEoWkDfA",
    "token_symbol": "DEGEN2",
    "narrative_hint": "AI agent meme",
    "discovered_at": "2026-05-26T07:00:00Z",
    "raw_metrics": {
        "tvl_usd": 84_500,
        "volume_24h_usd": 1_200_000,
        "fees_24h_usd": 14_500,
        "holders": 380,
        "top10_concentration_pct": 41.2,
        "creator_age_hours": 6,
    },
}


async def main() -> None:
    config_path = "config.toml"
    if not Path(config_path).exists():
        config_path = "config.example.toml"
    config = load_config(config_path)

    brain = Brain(config)
    await brain.init()

    print("=== HERMES CRYPTO BRAIN DEMO ===\n")
    print("Feeding synthetic signal through pipeline...\n")

    await brain.process_signal(SYNTHETIC_SIGNAL)

    print(f"\nDecisions today: {len(brain._decisions_today)}")
    for d in brain._decisions_today:
        print(
            f"  → {d['candidate_id'][:10]}.. "
            f"{d['decision']} (conf={d['confidence']:.2f})"
        )

    await brain.stop()


if __name__ == "__main__":
    asyncio.run(main())
