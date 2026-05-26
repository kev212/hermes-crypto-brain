"""Hermes Crypto Brain — Orchestrator entrypoint.

Coordinates the 5-agent pipeline:
  Scout -> Risk -> Memory -> Signal -> Reporter

Reads signals from existing bot stack via SQLite/HTTP/Telegram,
runs them through the reasoning pipeline, persists outputs, and
emits decisions + daily briefs.
"""

from __future__ import annotations

import asyncio
import os
import signal as os_signal
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from loguru import logger

from . import db
from .agents import (
    Candidate,
    MemoryAgent,
    ReporterAgent,
    RiskAgent,
    ScoutAgent,
    SignalAgent,
)
from .agents.risk import RiskAgent as _RA
from .agents.scout import ScoutAgent as _SA
from .agents.signal import SignalAgent as _SiA
from .llm import LLMRouter
from .utils import load_config


class Brain:
    def __init__(self, config: dict):
        self.config = config
        self.brain_cfg = config["brain"]
        self.router = LLMRouter(config)

        self.scout = ScoutAgent(self.router)
        self.risk = RiskAgent(self.router)
        self.signal_agent = SignalAgent(self.router)
        self.memory = MemoryAgent(self.brain_cfg["sqlite_path"])
        self.reporter = ReporterAgent(self.router)

        self._stop = asyncio.Event()
        self._decisions_today: list[dict[str, Any]] = []
        self._dossiers_today: list[dict[str, Any]] = []

    async def init(self) -> None:
        # Ensure data directory exists
        Path(self.brain_cfg["sqlite_path"]).parent.mkdir(parents=True, exist_ok=True)
        await db.init_db(self.brain_cfg["sqlite_path"])
        await self.memory.init_schema()
        logger.info("Brain initialized")

    async def process_signal(self, raw_signal: dict[str, Any]) -> None:
        """Run a single signal through the agent pipeline."""
        # 1. Scout
        candidate = await self.scout.process(raw_signal)
        if not candidate:
            return
        await db.save_candidate(self.brain_cfg["sqlite_path"], self.scout.to_dict(candidate))

        # 2. Risk (only if needed)
        dossier = await self.risk.assess(candidate)
        if dossier:
            d_dict = self.risk.to_dict(dossier)
            await db.save_dossier(self.brain_cfg["sqlite_path"], d_dict)
            self._dossiers_today.append(d_dict)

        # 3. Memory recall
        memory_hits = await self.memory.recall(candidate, limit=5)
        memory_payload = [
            {
                "symbol": h.symbol,
                "outcome": h.outcome,
                "pnl_pct": h.pnl_pct,
                "lesson": h.lesson,
                "similarity": h.similarity,
            }
            for h in memory_hits
        ]

        # 4. Signal decision
        decision = await self.signal_agent.decide(candidate, dossier, memory_payload)
        if decision:
            d_dict = self.signal_agent.to_dict(decision)
            await db.save_decision(self.brain_cfg["sqlite_path"], d_dict)
            self._decisions_today.append(d_dict)
            logger.info(
                f"[{candidate.symbol}] -> {decision.decision} "
                f"(conf={decision.confidence:.2f}, size={decision.size_factor:.2f})"
            )

    async def run_loop(self) -> None:
        """Main loop — listens for signals from configured sources."""
        logger.info("Brain main loop started (mode={})", self.brain_cfg["mode"])

        # NOTE: in production this loop would poll the bot SQLite DBs and
        # ingest new signals. For demo / scaffolding we expose an async
        # input queue that other modules push to.
        while not self._stop.is_set():
            await asyncio.sleep(5)

    async def stop(self) -> None:
        self._stop.set()
        await self.router.aclose()
        logger.info("Brain stopped")


async def main() -> None:
    load_dotenv()

    # Try config.toml first, fall back to example for first-run scaffolding
    config_path = "config.toml"
    if not Path(config_path).exists():
        logger.warning("config.toml not found; using config.example.toml for demo")
        config_path = "config.example.toml"

    config = load_config(config_path)
    brain = Brain(config)
    await brain.init()

    loop = asyncio.get_running_loop()
    for sig in (os_signal.SIGINT, os_signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(brain.stop()))

    try:
        await brain.run_loop()
    finally:
        await brain.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(0)
