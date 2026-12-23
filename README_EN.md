<div align="center">

# LLM Context & ACE Memory Management System (`llm-ace-memory`)

[**中文**](./README.md) · **English (Current)** · [**For AI Agents (`AGENTS.md`)**](./AGENTS.md)

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20Stdlib%20Only-2ea44f)](./pyproject.toml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](./LICENSE)
[![Obsidian 2-Partition](https://img.shields.io/badge/Obsidian-2--Partition%20Vault-7C3AED?logo=obsidian&logoColor=white)](./vault_template)

**A lightweight, self-evolving context engineering & memory management framework for LLMs and coding agents**  
4-Layer OS Memory Hierarchy × 2-Partition Obsidian Vault × Post-Task ACE Delta Evolution × Structured Forgetting (RD-Forget)  
100% Python 3.9+ standard library, zero pip dependencies, bilingual CN/EN support.

[Architecture Spec (EN)](./docs/ARCHITECTURE.md) · [架构规范 (中文)](./docs/ARCHITECTURE_CN.md) · [Forgetting Policy (EN)](./docs/FORGETTING_POLICY_EN.md) · [遗忘机制 (中文)](./docs/FORGETTING_POLICY.md) · [Agent Drop-in Snippet](./templates/AGENTS_SNIPPET.md)

</div>

---

## 💡 What Problems Does This Framework Solve?

In long-horizon LLM & coding-agent projects, stuffing ever-longer prompts or endlessly appending to Markdown notes quickly hits four failure modes:

1. **Context Rot from Unbounded Appends**: State docs bloat until stale decisions conflict with current rules, agents ignore core invariants, and token costs spike.  
   👉 **Solution**: **4-Layer OS Memory Hierarchy** — immutable L0 Core (`decay = 0`), ephemeral L1 Scratchpad pruned on task close, size-capped L2 Active Frontier (`<= 4.5K` chars, overflow auto-archived), and battle-ranked L3 Playbook.
2. **Brevity Bias & Context Collapse**: Asking an LLM to "summarize and rewrite" the entire ruleset erases concrete API names, numeric thresholds, and edge-case fixes into vague platitudes.  
   👉 **Solution**: **ACE Incremental Delta Evolution** — LLMs never rewrite the full Playbook; they emit minimal atomic ops (`ADD` / `VOTE` / `MERGE` / `RETIRE`) applied by a deterministic Python Grow-and-Refine merger, enabling **self-improvement without fine-tuning model weights**.
3. **Memory Poisoning vs. Catastrophic Amnesia**: Outdated or misleading rules keep sabotaging future runs, yet physically deleting them destroys historical traceability.  
   👉 **Solution**: **Structured Forgetting (RD-Forget) + Battle-Score Retirement** — bullets are ranked by `helpful - 2*harmful`, auto-retire into `99_cold/` at `harmful >= 3` (0 tokens in normal runs), and remain 100% recallable on demand via `--mode history`.
4. **Human-AI Noise, Cross-Model Degradation & Idle GPU Waste**: Humans need rich visual design docs while LLMs need dense fixed-schema memory; free-form notes degrade across model swaps, and polling daemons waste local VRAM.  
   👉 **Solution**: **2-Partition Obsidian Vault** + **fixed-schema JSON/JSONL handoff** + **post-task on-demand execution** (zero polling; Ollama unloads immediately to `0 GB` idle VRAM).

---

## 🚦 Two Entrypoints: Built Separately for Humans vs. AI Agents

This repository dogfoods its own dual-audience architecture:

| Audience | Files | Purpose |
|---|---|---|
| **👤 For Humans (Human Zone)** | [README_EN.md](./README_EN.md) · [README.md](./README.md)<br>[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) · [docs/FORGETTING_POLICY_EN.md](./docs/FORGETTING_POLICY_EN.md) | Understand the architecture, mind maps, forgetting model, and paper citations |
| **🤖 For AI Agents (AI Zone)** | [AGENTS.md](./AGENTS.md) · [CLAUDE.md](./CLAUDE.md)<br>[AI_BOOTSTRAP.md](./AI_BOOTSTRAP.md) · [llms.txt](./llms.txt) | **Hand this repo to any AI agent and it immediately knows what to do!** |

### ⚡ One-Prompt Setup (Paste into Claude Code / Cursor / Codex / Antigravity)

```text
Read AGENTS.md and AI_BOOTSTRAP.md in https://github.com/948245132/llm-ace-memory, then follow the bootstrap runbook to deploy and integrate this 4-layer ACE memory management system into my current workspace project (use `--lang en` for the Human Gallery).
```

> Upon reading `AGENTS.md` and `AI_BOOTSTRAP.md`, your AI agent automatically: (1) inspects your target workspace, (2) initializes the 2-partition Obsidian vault, (3) configures `ace_memory.config.json` and seeds L0 Core / L2 Frontier / Route-A Contracts, (4) wires `templates/AGENTS_SNIPPET.md` into your project's `AGENTS.md`/`CLAUDE.md`, and (5) verifies `vault-sync` + `pack` + `post-task --no-llm`.

---

## 1. System Mind Map

```mermaid
mindmap
  root(("LLM Context & ACE Memory"))
    P0["Dual-Audience Repo Design"]
      U1["Human Zone (Bilingual EN / CN)"]
        U1a["README, Architecture & Forgetting Docs"]
      U2["AI Zone (Pure English, Zero Ambiguity)"]
        U2a["AGENTS.md / CLAUDE.md / llms.txt"]
        U2b["AI_BOOTSTRAP.md Deterministic Runbook"]
    P1["2-Partition Obsidian Vault"]
      H1["01_Human_Gallery"]
        H1a["Switchable --lang en or --lang zh"]
        H1b["Design specs & visual tool hub"]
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
      E1["Zero polling daemon (post-task)"]
        E1a["Immediate Ollama VRAM unload (0 GB idle)"]
      E2["Reflector + Curator minimal Delta Ops"]
        E2a["Never rewrites full Playbook (anti-collapse)"]
      E3["Deterministic Grow-and-Refine Merger"]
        E3a["Same-domain Jaccard dedup -> helpful+1"]
        E3b["Auto-retire harmful >= 3"]
        E3c["4-gate merge guard & rolling backups"]
    P5["Zero-Dependency Portability"]
      B1["Python 3.9+ stdlib only"]
      B2["Ollama / OpenAI-compatible / --no-llm"]
```

---

## 2. Runtime & Post-Task ACE Evolution Loop

```mermaid
flowchart LR
    subgraph PRE["1. Pre-Task Assembly (0 LLM Cost)"]
        PACK["ace-mem pack"]
        L0["L0 Core Invariants"]
        L2["L2 Active Frontier + Contracts"]
        L3["L3 ACE Playbook (Battle-Score Ranked)"]
        L0 --> PACK
        L2 --> PACK
        L3 --> PACK
    end

    subgraph RUN["2. Execution (Generator)"]
        GEN["Any Backbone LLM / Coding Agent"]
        L1["L1 Scratchpad (Working Notes + Packed Rule IDs)"]
        LOG["Objective Feedback (Tests / Compiler / Logs)"]
        PACK --> GEN
        GEN <--> L1
        GEN --> LOG
    end

    subgraph POST["3. Post-Task On-Demand Evolution (ace-mem post-task)"]
        S0["S0 Deterministic Slim (Overflow -> 99_cold + Prune Done)"]
        RC["Reflector + Curator (Minimal JSON Delta Ops Only)"]
        GR["Python Grow-and-Refine Merger (Jaccard Dedup / Auto-Retire / Guards)"]
        SYNC["Obsidian Vault Sync + Link Audit + Unload VRAM to 0 GB"]
        LOG --> S0
        L1 --> S0
        S0 --> RC
        RC --> GR
        GR --> SYNC
    end

    SYNC -. "Higher-Signal Playbook for Next Task" .-> L3
```

---

## 3. Playbook Evolution & Structured Forgetting State Machine

> See the full 4-layer forgetting specification, thresholds, and recall/recovery SOP in 👉 [**docs/FORGETTING_POLICY_EN.md**](./docs/FORGETTING_POLICY_EN.md) ([中文](./docs/FORGETTING_POLICY.md)).

```mermaid
stateDiagram-v2
    [*] --> Active : ADD (new atomic bullet, helpful=1)
    Active --> Active : VOTE helpful (+1) or duplicate ADD Jaccard dedup (+1)
    Active --> Active : PROMOTE (upgrade to global if guard-clean)
    Active --> MergedCold : MERGE (4-gate guard passed -> merged_into)
    Active --> RetiredCold : harmful >= 3 and harmful > helpful (auto-retire)
    Active --> RetiredCold : RETIRE (explicit deprecation)
    MergedCold --> HistoryUnlock : pack --mode history (on-demand recall)
    RetiredCold --> HistoryUnlock : pack --mode history (on-demand recall)
```

---

## 4. Research Foundations & Paper-to-Code Mapping

Every mechanism in this framework is grounded in peer-reviewed / preprint agent memory research:

| Paper | Authors & Venue / arXiv | Core Mechanism Borrowed | Codebase Mapping |
|---|---|---|---|
| **ACE**: *Agentic Context Engineering: Evolving Contexts for Self-Improving Language Models* | Qizheng Zhang, Changran Hu, James Y. Zou, Kunle Olukotun et al. (ICLR 2026, [`arXiv:2510.04618`](https://arxiv.org/abs/2510.04618)) | Frozen-weight self-improvement via `Generator → Reflector → Curator` incremental **Delta updates** + `Grow-and-Refine`, eliminating Brevity Bias & Context Collapse | `ace_engine.py` (`run_ace_reflect_curate`, `apply_ace_deltas`), `hub.py` (`ace_battle_score`, `rules_compact.jsonl`) |
| **MemGPT**: *Towards LLMs as Operating Systems* | Charles Packer, Sarah Wooders, Ion Stoica, Joseph E. Gonzalez et al. ([`arXiv:2310.08560`](https://arxiv.org/abs/2310.08560)) | OS-inspired virtual memory hierarchy separating Core, Working, and Archival tiers | `hub.py` 4-layer hierarchy (`10_core` / `20_active` / `30_rules` / `99_cold`) |
| **Filesystem-Based Memory**: *Organization, Evolution, and Sustainability* | Sizhe Zhou, Sheldon Yu, ..., Jiawei Han ([`arXiv:2607.26637`](https://arxiv.org/abs/2607.26637)) | Markdown/JSON filesystem directory tree as long-term agent memory; full Organize / Evolve / Sustain lifecycle; active cleanup & merge over unbounded append | `ace_engine.py` (`slim_memory`, `cleanup_hygiene`, `post-task`), `vault_sync.py` |
| **RD-Forget**: *What Should an Agent Forget? Separating What Is Stored from What Is Used* | Yuhang Li, Yuchen Li ([`arXiv:2609.10263`](https://arxiv.org/abs/2609.10263)) | Decouples retained source storage from query-conditioned prompt admission (0-token default suppression of obsolete facts + on-demand historical recall) | `hub.py` (`pack_context --mode history`), `99_cold/` 0-token default masking |
| **MoM / P-Mem**: *Memory of Memory* | Bowen Qin, Yao Lu ([`arXiv:2609.25054`](https://arxiv.org/abs/2609.25054)) | Exposes a concise Active Frontier while retaining displaced state provenance for 100% error recovery | `active_state.md` (≤4.5K cap), `merged_into`/`merged_from` provenance, `.ace_memory/backups/` rolling snapshots |
| **Memory Portability**: *Does Your Agent's Memory Survive a Model Upgrade?* | Ankit Goyal, Jaideep Ray (LinkedIn, [`arXiv:2609.05339`](https://arxiv.org/abs/2609.05339)) | Free-form notes degrade sharply across model swaps, whereas fixed-schema structured stores preserve near-lossless portability | Fixed-schema JSON/JSONL interchange (`core_compact.json`, `contracts.json`, `rules_compact.jsonl`) |
| **Authority Collapse**: *When Memory Becomes Authority* | [`arXiv:2608.01679`](https://arxiv.org/abs/2608.01679) | Consolidation stripping source authority causes privilege escalation; archival memory must never override top-level invariants | `<!-- UNTRUSTED_ARCHIVE_DATA -->` prompt fence & L0 Core immutability guard |
| **SCM**: *Self-Controlled Memory* & *Sleep-Consolidated Memory* | [`arXiv:2304.13343`](https://arxiv.org/abs/2304.13343) / [`arXiv:2604.20943`](https://arxiv.org/abs/2604.20943) | Controlled multi-route context retrieval + off-loop consolidation & algorithmic forgetting | 3-route `pack` (`exact` / `task` / `history`) + post-task offline consolidation |
| **MemoryBank**: *Enhancing LLMs with Long-Term Memory* | Wanjun Zhong, Lianghong Guo et al. (AAAI 2024, [`arXiv:2305.10250`](https://arxiv.org/abs/2305.10250)) | Tiered memory retention & access-reinforced importance | `hits` reinforcement counter in `rules_compact.jsonl` battle ranking |

> **Acknowledgment**: Further synthesis inspired by [Haozhe-Xing/agent_learning](https://github.com/Haozhe-Xing/agent_learning) (*AI Agent Development from Scratch* — Memory & Context Engineering chapters).

---

## 5. Quick Start (5 Minutes, Zero Pip Dependencies)

```bash
git clone https://github.com/948245132/llm-ace-memory.git
cd llm-ace-memory

# 1. Initialize an empty 2-partition Obsidian vault (choose --lang en or --lang zh for Human Gallery)
PYTHONPATH=src python3 -m ace_memory --vault ./my_vault init --lang en

# 2. Pack task context (L0 Core + L2 Frontier + L1 Scratchpad + battle-ranked L3 Playbook)
PYTHONPATH=src python3 -m ace_memory --vault ./my_vault pack --domain backend --task T-01

# 3. Record ephemeral task notes in L1 Scratchpad
PYTHONPATH=src python3 -m ace_memory --vault ./my_vault scratch set T-01 status "tests passing"

# 4. Run post-task ACE closure (slim + Delta merge + Obsidian sync + Ollama VRAM unload)
PYTHONPATH=src python3 -m ace_memory --vault ./my_vault post-task \
  --task "add-http-timeouts" \
  --outcome pass \
  --domain backend \
  --note "Always set explicit timeout=15 on outbound HTTP requests to prevent worker hangs." \
  --close-task T-01

# 5. Run unit tests (zero external API or GPU required)
python3 -m unittest discover -s tests -v
```

Add `--no-llm` to `post-task` for deterministic offline execution at zero API / zero GPU cost.

---

## Open-source privacy

Follow the [privacy checklist](./AGENTS.md#open-source-privacy). Verify the author, committer and sign-offs before committing. Use a public alias and GitHub noreply address. Review each outgoing commit, attachment and screenshot for personal details, machine paths, hostnames and credentials.

Keep live vaults outside public repositories or verify that the target project ignores the entire vault before initialization. Use synthetic data in `vault_template/` and leave secrets blank in `.env.example`. Sanitize CLI output and logs before sharing them or sending them to remote models. If a credential leaks, pause publication and revoke or rotate it immediately.

---

## License

[Apache License 2.0](./LICENSE)
