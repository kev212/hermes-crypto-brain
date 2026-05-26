"""Smoke test — config loads + agent classes import cleanly."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def test_config_example_loads():
    from src.utils import load_config
    cfg = load_config("config.example.toml")
    assert "brain" in cfg
    assert "providers" in cfg
    assert "agents" in cfg
    assert cfg["agents"]["risk"]["provider"] in {"claude", "mimo", "openai", "deepseek"}


def test_agent_imports():
    from src.agents import (
        ScoutAgent, RiskAgent, SignalAgent, MemoryAgent, ReporterAgent
    )
    for cls in [ScoutAgent, RiskAgent, SignalAgent, MemoryAgent, ReporterAgent]:
        assert cls is not None


def test_router_construction():
    from src.utils import load_config
    from src.llm import LLMRouter
    cfg = load_config("config.example.toml")
    router = LLMRouter(cfg)
    assert router.providers == cfg["providers"]
    assert router.agents == cfg["agents"]


if __name__ == "__main__":
    test_config_example_loads()
    test_agent_imports()
    test_router_construction()
    print("✅ All smoke tests passed")
