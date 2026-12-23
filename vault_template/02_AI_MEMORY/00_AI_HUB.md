---
id: ai-memory-hub
type: ai-hub
audience: ai
status: active
lang: en
cues: ["ai-memory", "core", "active-frontier", "scratchpad", "playbook", "post-task"]
verified_at: 2026-12-23
summary: "Machine-first AI working memory hub: 4 layers, 3-route packer, post-task ACE Delta evolution"
---

# 02 · AI Working Memory Hub (Post-Task Autonomous ACE Engine)

> **Human Gallery**: [[00_Home|01_Human_Gallery]] | **Language Mode**: `en`  
> **Trigger Policy**: **Post-task on-demand** (`ace-mem post-task`, zero polling daemon).

---

## 1. Fast Machine Read Order

| Tier | Primary File | Size / Count | Purpose & Wikilinks |
|---|---|---:|---|
| **Index** | `00_AI_INDEX.json` | `1.3 KB` | Instant manifest (paths, SHAs, active scratchpad, CLI commands) |
| **L0 Core** | `10_core/core_compact.json` · [[core_rules]] | `0.2 KB` | Immutable invariants (`decay = 0.0`, never overridden by archive) |
| **L1 Scratchpad** | `20_active/scratchpad.json` | `0` active | Ephemeral task KV notes; auto-harvests packed rule IDs & prunes on close |
| **L2 Frontier** | [[active_state]] · `20_active/contracts.json` | `0.6 KB` | Capped `<= 4500` chars; overflow migrates to [[milestones_archive]] |
| **L3 Playbook** | `30_rules/rules_compact.jsonl` · [[rules_index]] | `0` active | ACE atomic rules ranked by battle score (`helpful - 2*harmful`) |
| **Cold Archive** | [[milestones_archive]] · [[superseded_rules]] · [[lifecycle_log]] | `0.5 KB` | RD-Forget: 0 tokens by default; unlocked only via `--mode history` |

---

## 2. Post-Task ACE Evolution Status

- **State**: `standby_on_demand` | **Provider**: `ollama` | **Last Model**: `qwen3:8b`
- **Last Task**: `none` | **Outcome**: `n/a` | **Timestamp**: `not_run_yet`
- **Last Receipt**: `post-task on-demand trigger; auto-unloads VRAM` (audit trail: [[lifecycle_log]])
- **Anti-Collapse Discipline**: LLMs emit minimal Delta Ops (`ADD` / `VOTE` / `MERGE` / `RETIRE` / `PROMOTE`) and NEVER rewrite the full Playbook. Deterministic Python Grow-and-Refine handles Jaccard deduplication (`>= 0.45`) and auto-retires rules when `harmful >= 3` and `harmful > helpful`.
