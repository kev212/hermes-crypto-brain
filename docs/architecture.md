# Architecture

## Overview

Hermes Crypto Brain is a **metacognitive reasoning layer** that sits
above existing trading bots. It does not replace bots — it augments
them with multi-agent reasoning the bots themselves cannot perform.

## Pipeline

```
raw signal (bot output)
    │
    ▼
┌───────────┐
│   SCOUT   │  fast model — normalize & classify
└───────────┘
    │
    ▼
┌───────────┐         ┌────────────┐
│   RISK    │◀────────│ enrichment │  (on-chain, social)
└───────────┘         └────────────┘
    │
    ▼
┌───────────┐         ┌────────────┐
│  MEMORY   │◀────────│  trade DB  │  (past lessons)
└───────────┘         └────────────┘
    │
    ▼
┌───────────┐
│  SIGNAL   │  fuse all → BUY / SKIP / WATCH
└───────────┘
    │
    ▼
┌───────────┐
│ REPORTER  │  daily brief (07:00 WIB)
└───────────┘
```

## Why Multi-Agent?

A single LLM prompt cannot:

1. **Process volume** — Scout cycles every 10s; Risk runs only on
   filtered candidates. Different models for different latency budgets.
2. **Switch reasoning depth** — fast classifier ≠ deep risk analyst.
   Different temperature/model profiles.
3. **Maintain memory hygiene** — Memory Agent owns retrieval; Signal
   Agent owns synthesis. Separation of concerns.
4. **Produce narrative** — Reporter generates human-readable briefs;
   Signal produces machine decisions. Different output shapes.

## Provider Routing

`src/llm/router.py` abstracts provider choice. Each agent picks the
model best suited to its task:

| Agent | Profile | Primary | Fallback |
|-------|---------|---------|----------|
| Scout | fast/cheap | DeepSeek v4 Flash | MiMo Mini |
| Risk | deep reasoning | Claude Opus | MiMo V2.5 Reasoning |
| Signal | balanced | Claude Sonnet | MiMo V2.5 |
| Memory | retrieval | DeepSeek v4 Flash | n/a (SQL) |
| Reporter | narrative | Claude Sonnet | MiMo V2.5 |

When MiMo keys arrive, just flip `enabled = true` in `config.toml`.
No code change needed.

## Data Flow

1. **Sources** — bot SQLite DBs polled at configured intervals
2. **Pipeline** — async queue feeds Scout → Risk → Memory → Signal
3. **Persistence** — every stage writes to `data/brain.db`
4. **Output** — decisions emitted to Telegram / dashboard / webhook

## Failure Modes

- **Provider down** → router falls back to alternate provider
- **Risk timeout** → candidate marked CAUTION, escalated to human
- **Memory empty** → Signal proceeds with `memory_weight=none`
- **All providers fail** → candidate parked in `watch` queue, retry
  next cycle

## Extension Points

- New bot source → implement `sources/<name>.py`, register in config
- New agent → drop into `agents/<name>.py`, wire into orchestrator
- New provider → add block in `config.toml`, router auto-discovers
- Vector RAG → swap `MemoryAgent.recall()` for embedding search

## Token Economics

Estimated daily burn at full operation:

```
Scout:    8,640 calls × 200 tok   = 1.7M tok/day
Risk:        50 calls × 8,000 tok =   0.4M tok/day
Signal:      50 calls × 3,000 tok =   0.15M tok/day
Memory:     100 calls × 1,500 tok =   0.15M tok/day
Reporter:     3 calls × 5,000 tok =   0.015M tok/day
                                    ─────────────
                                    ~2.5M tok/day
```

Active days reach 5M+ tokens/day. This is exactly the workload
profile MiMo's bulk-tier Token Plan is designed for.
