# AGENTS.md — Machine-First Instructions for AI Coding Agents

> **Audience**: AI Agents (Codex, Claude Code, Cursor, Antigravity, Windsurf, Cline, local agents).  
> **For Humans**: Read [README.md](./README.md) (中文) or [README_EN.md](./README_EN.md) (English).

---

## 1. Repository Two-Zone Map (Dogfooding Dual-Audience Design)

This repository itself is split into two clear zones:

- **AI Zone (Read These First — Pure English, Zero Ambiguity)**
  - `AGENTS.md` (this file) — Entrypoint rules & hard invariants
  - `AI_BOOTSTRAP.md` — Deterministic step-by-step runbook to install & wire this system into a user's project
  - `llms.txt` — Compact file & command map of the entire repository
  - `templates/AGENTS_SNIPPET.md` — Drop-in memory protocol snippet to copy into the user's target project
  - `src/ace_memory/` — Zero-dependency Python 3.9+ stdlib implementation (`ace-mem` CLI)

- **Human Zone (Bilingual CN/EN Explanations & Research Context)**
  - `README.md` (中文) / `README_EN.md` (English) — Mind maps, workflows, quickstart, paper references
  - `docs/ARCHITECTURE_CN.md` / `docs/ARCHITECTURE.md` — Storage schema, Delta Ops, anti-collapse guards
  - `docs/FORGETTING_POLICY.md` / `docs/FORGETTING_POLICY_EN.md` — 4-layer structured forgetting & RD-Forget policy

---

## 2. Immediate Action Protocol (When a User Asks You to Read/Use This Repo)

If the user hands you this repository and asks you to set up, adopt, or integrate this memory system into their project:

1. **Read `AI_BOOTSTRAP.md` completely** before making edits.
2. **Inspect the user's target workspace** to identify language, stack, key commands, and hard invariants.
3. **Ask at most 2 concise questions** (only if not already specified):
   - Where to place the Obsidian vault (default: `./vault` or user's Obsidian folder) and preferred Human Gallery language (`zh` or `en`)?
   - Which post-task LLM backend to configure (`ollama`, `openai`-compatible, or offline `--no-llm`)?
4. **Execute the deterministic setup** defined in `AI_BOOTSTRAP.md`:
   - Initialize the 2-partition vault (`ace-mem --vault <path> init --lang zh|en`)
   - Populate `10_core/core_rules.md`, `10_core/core_compact.json`, `20_active/active_state.md`, `20_active/contracts.json`, and `ace_memory.config.json` from the user's actual project
   - Append `templates/AGENTS_SNIPPET.md` into the user's project `AGENTS.md` / `CLAUDE.md`
   - Verify with `ace-mem vault-sync`, `ace-mem pack --mode task`, and `ace-mem post-task --no-llm`
5. **Report back in the user's language** with exact vault paths, CLI commands, and verification status.

---

## 3. Non-Negotiable Architecture Invariants

1. **NEVER rewrite `02_AI_MEMORY/30_rules/rules_compact.jsonl` in full.** All rule evolution MUST go through atomic Delta Ops (`ADD` / `VOTE` / `MERGE` / `RETIRE` / `PROMOTE`) via `post-task`, `vote`, or `apply_ace_deltas()`.
2. **NEVER mix audiences.** Human design docs & visual tools belong exclusively in `01_Human_Gallery/`; machine-first AI memory belongs exclusively in `02_AI_MEMORY/`.
3. **NEVER let Archive override L0 Core.** `10_core/core_rules.md` has `decay = 0.0` and strict precedence over `30_rules/` and `99_cold/`.
4. **NEVER run periodic polling daemons.** Memory evolution runs on demand via `ace-mem post-task` when a task finishes (and immediately unloads Ollama VRAM via `keep_alive: 0`).
5. **NEVER silently truncate required context.** If `pack` returns `REQUIRED_CONTEXT_OVER_BUDGET`, narrow `--sections`, slim `active_state.md`, or raise `--budget`.
6. **Zero external pip dependencies.** Any contribution to `src/ace_memory/` MUST use Python 3.9+ standard library only and pass `python3 -m unittest discover -s tests -v`.
