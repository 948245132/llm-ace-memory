[中文](./FORGETTING_POLICY.md) · **English (Current)** · [README](./../README_EN.md) · [Architecture Spec](./ARCHITECTURE.md)

# Forgetting & Active Decay Policy

> **Core Principle: Structured Forgetting ≠ Physical Deletion ([RD-Forget, `arXiv:2609.10263`](https://arxiv.org/abs/2609.10263)); Active Cleanup & Merge > Unbounded Append ([Filesystem-Based Memory, `arXiv:2607.26637`](https://arxiv.org/abs/2607.26637)).**

In long-horizon LLM agent workflows, **remembering everything indiscriminately is more dangerous than forgetting**. Unbounded accumulation causes Context Rot, stale-vs-current rule conflicts, and escalating token latency. This specification defines the 4-layer forgetting architecture, thresholds, 0-token cold masking, and on-demand recall/recovery procedures in `llm-ace-memory`.

---

## 1. Forgetting Decision Flow

```mermaid
flowchart TD
    IN["New Observation / Task Output"] --> Q0{"L0 Core Invariant?"}
    Q0 -- "Yes" --> K0["L0 Never Forgotten (decay = 0.0 / human-only edits)"]
    Q0 -- "No" --> Q1{"Memory Tier?"}

    Q1 -- "L1 Scratchpad" --> S1{"Task done OR stale > 72h?"}
    S1 -- "No" --> KEEP1["Keep in scratchpad.json"]
    S1 -- "Yes" --> PRUNE1["Hard Prune (release short-term working memory)"]

    Q1 -- "L2 Active Frontier" --> S2{"active_state.md > 4500 chars?"}
    S2 -- "No" --> KEEP2["Keep in L2 hot zone"]
    S2 -- "Yes" --> SNAP2["Rolling Backup Snapshot"] --> COLD2["Migrate overflow verbatim to 99_cold/milestones_archive.md (0 hot tokens)"]

    Q1 -- "L3 ACE Playbook" --> S3{"Evolution Event"}
    S3 -- "Duplicate ADD (Jaccard >= 0.45)" --> DEDUP["Discard bloat -> existing rule helpful + 1"]
    S3 -- "Redundant MERGE (4-gate pass)" --> MERGE["Mark sources merged_into -> move to cold"]
    S3 -- "harmful >= 3 & harmful > helpful" --> RETIRE["Auto-mark retired_harmful -> move to cold"]
    S3 -- "Explicit RETIRE" --> RETIRE2["Mark retired -> move to cold"]

    COLD2 --> MASK["99_cold/ Masked at 0 Tokens by Default (RD-Forget)"]
    MERGE --> MASK
    RETIRE --> MASK
    RETIRE2 --> MASK

    MASK -. "On-Demand Recall: pack --mode history" .-> RECALL["Unlocked inside UNTRUSTED_ARCHIVE_DATA fence"]
```

---

## 2. Four-Layer Forgetting Matrix

| Tier | Storage | Decay Model | Forgetting Mechanism | Default Prompt Cost | Recoverable? |
|---|---|---|---|---|---|
| **L0 Core** | `10_core/core_rules.md`<br>`10_core/core_compact.json` | **`decay = 0.0`** | Protected against `slim`, `RETIRE`, and archive overrides; human edits only | Always loaded (recommended ≤ 2.5K chars) | Git history |
| **L1 Scratchpad** | `20_active/scratchpad.json` | **Short-term TTL** | Physically pruned on `--close-task` (`done`) or when older than `72h` | Only active `--task` | Distilled lessons live in L3 |
| **L2 Active Frontier** | `20_active/active_state.md` | **Hard Size Cap** (`4500` chars) | Keeps top 2 sections; snapshots & migrates older sections verbatim to `99_cold/milestones_archive.md` | Strictly ≤ 4.5K chars | ✅ 100% intact via `--mode history` |
| **L3 ACE Playbook** | `30_rules/rules_compact.jsonl` | **Battle-Score Selection + Folding** | (1) Duplicate `ADD` folds into `helpful+1`<br>(2) Guarded `MERGE` transitions sources to `merged_into:<id>`<br>(3) `harmful >= 3` & `> helpful` auto-retires to `retired_harmful` | Active rules only, sorted by `helpful - 2*harmful` | ✅ 100% provenance in `99_cold/superseded_rules.md` |
| **99_cold Archive** | `99_cold/*.md` | **RD-Forget Masking** | Never physically deleted; masked completely from default `pack --mode task` | **0 Tokens** | ✅ On-demand via `--mode history` / `--include-superseded` |

---

## 3. On-Demand Recall, Rollbacks & Tuning

```bash
# Recall archived milestones & merged/retired rules on demand
ace-mem pack --mode history --query <keyword>

# Hybrid exact + in-memory FTS5 search including cold & superseded entries
ace-mem search <keyword> --include-superseded

# Deterministically record harmful feedback (auto-retires at threshold)
ace-mem vote <RULE_ID> --harmful
```

- **Rolling Rollback Safety Net**: Every mutating `slim` or `ace_delta` run snapshots affected files under `<vault>/.ace_memory/backups/` (capped at `max_rolling_backups = 20`).
- **Reviving a Retired Rule**: Edit its line in `02_AI_MEMORY/30_rules/rules_compact.jsonl` back to `"state":"active"` (and reset `"harmful":0`), then run `ace-mem vault-sync`.
- **Tunable Parameters (`ace_memory.config.json`)**: `active_frontier_max_chars` (`4500`), `scratchpad_stale_hours` (`72`), `dedup_jaccard_threshold` (`0.45`), `merge_min_jaccard` (`0.08`), `auto_retire_harmful_min` (`3`), `max_rolling_backups` (`20`).
