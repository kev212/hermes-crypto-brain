# Hermes Crypto Brain 🧠

> **Metacognitive multi-agent reasoning layer for autonomous crypto trading bots.**
> *"Your bots see prices. Hermes Brain sees stories."*

[![Status](https://img.shields.io/badge/status-active-success)]()
[![Stack](https://img.shields.io/badge/stack-python%20%7C%20mimo%20%7C%20multi--llm-blue)]()
[![License](https://img.shields.io/badge/license-MIT-green)]()

---

## The Problem

Rule-based trading bots are **bisu** — they execute, but they cannot reason.
When a bot loses money, it cannot answer:

- *Why did this token rug despite passing 12 anti-rug filters?*
- *What narrative was happening on social before this pump?*
- *Did the bot miss a lesson it should have learned 7 trades ago?*

Modern crypto trading needs **long-chain reasoning across heterogeneous signals**:
on-chain data, social narrative, holder concentration, dev wallet behavior,
historical pattern matching, and meta-cognitive self-critique.

This is exactly what **multi-agent LLM orchestration** is for.

---

## The Architecture

Hermes Crypto Brain sits **above** existing trading infrastructure
(Meteora LP bots, pump.fun snipers, perp DEX market makers) and adds
a **5-agent reasoning layer**:

```
┌─────────────────────────────────────────────────────────────┐
│                   HERMES CRYPTO BRAIN                       │
│                                                             │
│   ┌──────────┐     ┌──────────┐     ┌──────────┐           │
│   │  SCOUT   │────▶│   RISK   │────▶│  SIGNAL  │           │
│   │  Agent   │     │  Agent   │     │  Agent   │           │
│   └──────────┘     └──────────┘     └──────────┘           │
│        │                │                 │                 │
│        ▼                ▼                 ▼                 │
│   ┌─────────────────────────────────────────────┐          │
│   │            MEMORY AGENT (RAG)                │          │
│   │  past trades · lessons · pattern library    │          │
│   └─────────────────────────────────────────────┘          │
│                          │                                  │
│                          ▼                                  │
│                   ┌──────────────┐                         │
│                   │   REPORTER   │                          │
│                   │  Daily Brief │                          │
│                   └──────────────┘                         │
└─────────────────────────────────────────────────────────────┘
              ▲                                ▼
              │                                │
   ┌──────────┴──────────┐         ┌──────────┴──────────┐
   │  Trading Bot Layer  │         │  Telegram / Email   │
   │ ────────────────── │         │ ────────────────── │
   │ • Meteora LP bots   │         │ • Decision logs     │
   │ • pump.fun snipers  │         │ • Daily intelligence│
   │ • perp DEX MM       │         │ • Risk alerts       │
   └─────────────────────┘         └─────────────────────┘
```

### Agent Responsibilities

| Agent | Role | Reasoning Depth |
|-------|------|-----------------|
| **Scout** | Ingests raw signals from bot stack (token discovery, LP candidates, perp spreads) | Shallow — preprocessing |
| **Risk** | Deep token analysis: narrative, holder distribution, dev history, social sentiment | **Deep** — long-chain reasoning |
| **Signal** | Fuses Scout + Risk + Memory output into actionable decision (BUY / SKIP / EXIT) | Medium — multi-input synthesis |
| **Memory** | RAG over past trades and lessons; retrieves relevant precedents | Medium — retrieval + matching |
| **Reporter** | Generates human-readable daily intelligence brief | Medium — narrative generation |

---

## Why Multi-LLM?

Different agents need different model profiles:

```toml
scout    → fast/cheap     (DeepSeek v4 Flash, MiMo Mini)
risk     → deep reasoning (Claude Opus, MiMo V2.5 Reasoning, GPT-5)
signal   → balanced       (Claude Sonnet, MiMo V2.5)
memory   → embeddings     (text-embedding-3-large, MiMo Embed)
reporter → narrative      (Claude Sonnet, MiMo V2.5)
```

The `llm/router.py` layer abstracts provider choice. Each agent picks
the model best suited to its task — and **MiMo V2.5 series is a
first-class provider**, especially for `risk` (long-chain reasoning)
and `reporter` (narrative quality).

---

## Token Burn Profile

Estimated daily consumption at full operation:

| Agent | Calls/day | Avg tokens/call | Daily tokens |
|-------|-----------|-----------------|--------------|
| Scout | 8,640 (every 10s) | 200 | 1.7M |
| Risk | ~50 (per candidate) | 8,000 (long-chain) | 400K |
| Signal | ~50 | 3,000 | 150K |
| Memory | ~100 (RAG queries) | 1,500 | 150K |
| Reporter | 3 (daily briefs) | 5,000 | 15K |
| **Total** | | | **~2.5M tokens/day** |

This is conservative. Active days with high candidate flow can reach
**5M+ tokens/day**.

---

## Quick Start

```bash
# 1. Clone & install
git clone https://github.com/kev212/hermes-crypto-brain.git
cd hermes-crypto-brain
pip install -r requirements.txt

# 2. Configure providers
cp config.example.toml config.toml
# Edit: add your MiMo / Claude / DeepSeek API keys

# 3. Initialize DB
python -m src.db init

# 4. Run the brain
python -m src.orchestrator

# 5. (Optional) Run with Docker
docker-compose up -d
```

---

## Integration with Existing Bots

Hermes Brain reads bot output via:

1. **SQLite shared databases** — `meteora-daily-top-lpers/lpers_history.db`
2. **Telegram channel ingestion** — alert bots feed signals
3. **HTTP webhooks** — bots POST candidates to `/api/scout`

The Brain does **not replace** existing bots. It augments them with
reasoning the bots themselves cannot perform.

---

## Roadmap

- [x] Multi-agent orchestrator skeleton
- [x] Multi-LLM router (Claude / DeepSeek / MiMo / GPT)
- [x] Scout agent (signal ingestion)
- [x] Risk agent (deep token analysis)
- [ ] Memory agent with vector RAG
- [ ] Auto-execution mode (currently advisory)
- [ ] Web dashboard for decision review

---

## License

MIT. Built by [@kev212](https://github.com/kev212) on top of
[Hermes Agent](https://hermes-agent.nousresearch.com/) infrastructure.
