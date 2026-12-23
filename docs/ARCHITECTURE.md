[中文](./ARCHITECTURE_CN.md) · **English (Current)** · [README](./../README_EN.md) · [AI Runbook](./../AI_BOOTSTRAP.md)

# Technical Architecture Specification

This document specifies the decoupled storage schemas, 3-route context assembly rules, ACE Delta Ops protocol, and deterministic Grow-and-Refine safety guards implemented in `llm-ace-memory`.

---

## 1. Dual-Partition Obsidian Architecture

The vault is strictly divided into two top-level directories so human design review and AI machine memory never pollute each other:

| Partition | Audience | Language | Maintained By | Purpose |
|---|---|---|---|---|
| `01_Human_Gallery/` | Humans | Configurable (`--lang en` or `--lang zh`) | Humans + optional `vault-sync` link enrichment | Design docs, architecture drafts, visualizers, dashboards |
| `02_AI_MEMORY/` | LLMs & Agents | Pure English (`ai_english_only: true` default) | Autonomous `ace-mem` CLI & post-task ACE engine | Compact JSON/JSONL memory, size-capped Active Frontier, Playbook, cold provenance |

Keeping `02_AI_MEMORY/` in pure ASCII English provides higher token density across tokenizers and lossless handoff across heterogeneous cloud and local models (consistent with [Goyal & Ray, `arXiv:2609.05339`](https://arxiv.org/abs/2609.05339)).

---

## 2. Four-Layer Memory Hierarchy

| Tier | Files | Decay / Lifecycle | Prompt Budget Policy |
|---|---|---|---|
| **L0 Core** | `10_core/core_rules.md`, `10_core/core_compact.json` | `decay = 0.0` (never auto-archived) | Always included first; archive data can NEVER override L0 |
| **L1 Scratchpad** | `20_active/scratchpad.json` | Task-scoped; pruned when marked `done` or older than `scratchpad_stale_hours` | Injected for the active `--task`; auto-records `_packed_rule_ids` |
| **L2 Active Frontier** | `20_active/active_state.md`, `20_active/contracts.json` | Auto-capped at `active_frontier_max_chars` (default `4500`); overflow sections migrate verbatim to `99_cold/milestones_archive.md` | Always included in `task`/`history` routes; `contracts.json` served via `exact` route |
| **L3 ACE Playbook + Cold Archive** | `30_rules/rules_compact.jsonl`, `99_cold/*` | Atomic evolution via Delta Ops; `99_cold/` masked at 0 tokens by default ([RD-Forget, `arXiv:2609.10263`](https://arxiv.org/abs/2609.10263)) | Playbook bullets ranked by `(helpful - 2*harmful, hits, valid_from)` and wrapped in `<!-- UNTRUSTED_ARCHIVE_DATA -->` |

---

## 3. ACE Playbook Entry Schema (`rules_compact.jsonl`)

Each line in `02_AI_MEMORY/30_rules/rules_compact.jsonl` is an atomic JSON object (inspired by [ACE, ICLR 2026, `arXiv:2510.04618`](https://arxiv.org/abs/2510.04618)):

```json
{
  "id": "ACE-backend-001",
  "section": "pitfall",
  "scope": "global",
  "domains": ["backend"],
  "state": "active",
  "helpful": 3,
  "harmful": 0,
  "hits": 4,
  "valid_from": "2026-01-15",
  "rule": "Always pass explicit timeout=15 to outbound HTTP requests to prevent worker hangs.",
  "ref": "ace:fix-http-timeout",
  "compacted_by": "qwen3:8b"
}
```

Valid `state` transitions:
- `active` — live Playbook bullet eligible for `pack --mode task`
- `partial-superseded` — active with partial replacement note
- `merged_into:<target_id>` — folded into a cleaner merged bullet (0 tokens by default; preserved for provenance per [MoM, `arXiv:2609.25054`](https://arxiv.org/abs/2609.25054))
- `retired_harmful` — auto-retired when `harmful >= auto_retire_harmful_min` and `harmful > helpful`
- `retired` — explicitly retired by Curator or human

---

## 4. ACE Delta Operations Contract

During `ace-mem post-task`, the Reflector + Curator LLM **never rewrites `rules_compact.jsonl`**. It emits only a compact JSON object:

```json
{
  "root_cause": "Concrete single-sentence root cause with exact API or threshold.",
  "votes": [
    {"id": "ACE-backend-001", "tag": "helpful"}
  ],
  "delta_ops": [
    {
      "op": "ADD",
      "section": "pitfall",
      "scope": "global",
      "domains": ["backend"],
      "rule": "Concrete rule (24..210 chars) preserving exact API/threshold."
    },
    {
      "op": "MERGE",
      "source_ids": ["ACE-backend-001", "ACE-backend-004"],
      "merged_id": "Merged-HttpTimeouts",
      "section": "pitfall",
      "scope": "global",
      "merged_rule": "Shorter lossless combined rule."
    }
  ]
}
```

Supported `delta_ops`: `ADD`, `VOTE`, `MERGE`, `RETIRE`, `PROMOTE`.

---

## 5. Eight Deterministic Safety Guards (`apply_ace_deltas` & `pack_context`)

Even small local models (e.g., 7B–9B) can be safely used as post-task Curators because all mutations pass through deterministic Python guardrails:

1. **Snapshot Before Mutation**: Rolling rollback backups under `.ace_memory/backups/` capped at `max_rolling_backups`.
2. **Jaccard Semantic Deduplication**: Before inserting an `ADD`, token Jaccard similarity is checked against active rules sharing an overlapping domain. If `jaccard >= dedup_jaccard_threshold` (default `0.45`), the duplicate `ADD` is converted into a `helpful + 1` reinforcement vote.
3. **Auto-Retire Harmful Rules**: Any bullet reaching `harmful >= auto_retire_harmful_min` (default `3`) with `harmful > helpful` is automatically transitioned to `retired_harmful` and masked into `99_cold/superseded_rules.md`.
4. **Four-Gate Merge Guard**:
   - **Hard Same-Domain Intersection**: source rules MUST share at least one domain.
   - **Lexical Overlap Guard**: Jaccard overlap across sources MUST be `>= merge_min_jaccard` (default `0.08`).
   - **Anti-Placeholder Guard**: rejects generic placeholder IDs like `Merged-Topic` or `Merged-Rule`.
   - **Strict Compression Guard**: `len(merged_rule)` MUST be strictly smaller than the combined length of source rules.
5. **Project Scope Isolation Guard**: Rules containing configured `project_guard_terms` cannot be promoted to `scope: global`.
6. **Language Purity Guard**: When `ai_english_only: true`, rules containing CJK Hanzi are rejected from `02_AI_MEMORY/`.
7. **Hard Context Budget & Authority Fence (`pack`)**: If required context exceeds `--budget`, `pack` fails closed with `REQUIRED_CONTEXT_OVER_BUDGET` (no silent truncation). Archive entries are always wrapped in `<!-- UNTRUSTED_ARCHIVE_DATA -->` to prevent Authority Collapse ([`arXiv:2608.01679`](https://arxiv.org/abs/2608.01679)).
8. **Runaway Local Model Prevention**: Ollama requests enforce explicit `num_predict` and `repeat_penalty`, and immediately issue `keep_alive: 0` after completion to restore `0 GB` idle VRAM.
