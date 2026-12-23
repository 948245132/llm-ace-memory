# LLM Context & ACE Memory Management System (`llm-ace-memory`)

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20Stdlib%20Only-2ea44f)](./pyproject.toml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](./LICENSE)

> **A zero-dependency, project-agnostic 4-layer LLM context & ACE (Agentic Context Engineering) memory management framework with structured forgetting (RD-Forget) and a 2-partition Obsidian vault.**

[中文 README](./README.md) · [Architecture Spec](./docs/ARCHITECTURE.md) · [Forgetting & Decay Policy (中文)](./docs/FORGETTING_POLICY.md) · [Agent Drop-in Snippet](./templates/AGENTS_SNIPPET.md)

---

## System Mind Map

```mermaid
mindmap
  root(("LLM Context & ACE Memory"))
    P1["2-Partition Obsidian Vault"]
      H1["01_Human_Gallery"]
        H1a["Design specs & architecture docs"]
        H1b["Visual tools & previewer hub"]
        H1c["Safe in-body wikilink enrichment"]
      A1["02_AI_MEMORY"]
        A1a["Pure-English high-density store"]
        A1b["Fixed-schema JSON & JSONL files"]
        A1c["Lossless cross-model handoff"]
    P2["4-Layer OS Memory Hierarchy"]
      L0["L0 Core (decay=0)"]
        L0a["Immutable invariants"]
        L0b["Never overridden by archive"]
      L1["L1 Task Scratchpad"]
        L1a["Single-file scratchpad.json"]
        L1b["Auto-tracks packed rule IDs"]
        L1c["Pruned on close or 72h TTL"]
      L2["L2 Active Frontier"]
        L2a["active_state.md capped <= 4.5K"]
        L2b["contracts.json exact lookup"]
        L2c["Auto-migrates overflow to cold archive"]
      L3["L3 ACE Playbook & Cold Archive"]
        L3a["rules_compact.jsonl atomic bullets"]
        L3b["Battle score helpful / harmful"]
        L3c["99_cold masked at 0 tokens (RD-Forget)"]
    P3["3-Route Zero-VRAM Packer"]
      R1["Route A - exact JSON contracts"]
      R2["Route B - task ranked by helpful - 2*harmful"]
      R3["Route C - history unlocks cold archive"]
      R4["Hard budget guard & in-memory FTS5 search"]
    P4["Post-Task ACE Evolution & Forgetting"]
      E1["Zero polling daemon"]
      E2["Immediate Ollama VRAM unload (0 GB idle)"]
      E3["Reflector + Curator minimal Delta Ops"]
      E4["Grow-and-Refine dedup, auto-retire & merge guards"]
    P5["Zero-Dependency Portability"]
      B1["Python 3.9+ stdlib only"]
      B2["Ollama & OpenAI-compatible APIs"]
      B3["Offline deterministic --no-llm mode"]
```

---

## Quick Start

```bash
git clone https://github.com/948245132/llm-ace-memory.git
cd llm-ace-memory

# 1. Initialize a clean empty 2-partition Obsidian vault
PYTHONPATH=src python3 -m ace_memory --vault ./vault init

# 2. Pack task context (L0 Core + L2 Frontier + L1 Scratchpad + battle-ranked L3 Playbook)
PYTHONPATH=src python3 -m ace_memory --vault ./vault pack --domain backend --task T-01

# 3. Record ephemeral working notes in L1 Scratchpad
PYTHONPATH=src python3 -m ace_memory --vault ./vault scratch set T-01 status "tests passing"

# 4. Run post-task ACE evolution closure (slim + Delta merge + Obsidian sync + unload VRAM)
PYTHONPATH=src python3 -m ace_memory --vault ./vault post-task \
  --task "add-http-timeouts" \
  --outcome pass \
  --domain backend \
  --note "Always set explicit timeout=15 on outbound HTTP requests to prevent worker hangs." \
  --close-task T-01

# 5. Run unit tests (zero external API or GPU required)
python3 -m unittest discover -s tests -v
```

See [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) for the complete schema & Delta Ops contract, and [docs/FORGETTING_POLICY.md](./docs/FORGETTING_POLICY.md) for the 4-layer structured forgetting & RD-Forget specification.
