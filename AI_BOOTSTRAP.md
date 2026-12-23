# AI_BOOTSTRAP.md — Deterministic Agent Runbook

> **Purpose**: When a user points an AI agent to this repository and says *"Read this repo and set up this memory system for my project"*, follow these exact steps in order. Do not improvise incompatible schemas or skip validation.

---

## Mode A: Deploy & Integrate into a User's Project

### Step 1 — Gather Minimal Inputs (Max 2 Questions)
Inspect the user's target repository first (`README`, package manifest, existing `AGENTS.md`/`CLAUDE.md`, git layout). Only ask for what cannot be inferred:
1. **Vault location & Human Gallery language**: Where should the Obsidian vault live (e.g., `./vault` or an existing Obsidian folder), and should `01_Human_Gallery/` use Chinese (`--lang zh`) or English (`--lang en`)?
2. **Post-task LLM backend**: Local `ollama` (with model name, e.g., `qwen3:8b`), an `openai`-compatible API (`base_url` + API key env var), or deterministic offline mode (`--no-llm`)?

### Step 2 — Install or Vendor the CLI (Zero Dependencies)
- Option 1 (Editable install into user's Python environment):
  ```bash
  pip install -e /path/to/llm-ace-memory
  ```
- Option 2 (Zero-install module invocation):
  ```bash
  PYTHONPATH=/path/to/llm-ace-memory/src python3 -m ace_memory --help
  ```

### Step 3 — Initialize the 2-Partition Obsidian Vault
```bash
ace-mem --vault <VAULT_PATH> init --lang <zh|en>
```
Verify the JSON output reports `"ok": true`, `"broken_wikilinks": []`, and `"ai_hanzi_violations": []`.

### Step 4 — Create `ace_memory.config.json` & Populate Initial Truth
Copy `ace_memory.config.example.json` into the user's project root as `ace_memory.config.json` and customize:
- `project_name`, `project_scope` (e.g., `"project:my-service"`), `vault_root`, `human_language` (`"zh"` or `"en"`).
- `ace.domains`: map the target project's real engineering domains to lowercase keywords.
- `ace.project_guard_terms`: list project-exclusive codenames/entities that must NEVER leak into `scope: global` rules.
- `llm`: configure `provider` (`ollama` or `openai`), `base_url`, `fast_model`, `reflector_model`, `unload_after_post_task`.

Then populate the starter files inside `<VAULT_PATH>/02_AI_MEMORY/` (keep pure English when `ai_english_only: true`):
1. **`10_core/core_rules.md`** (target `<= 2,500` chars): Put ONLY immutable non-negotiable invariants (tech stack versions, safety redlines, forbidden patterns, hard QA gates).
2. **`10_core/core_compact.json`**: Machine-compact mirror of those hard invariants.
3. **`20_active/active_state.md`** (strictly `<= 4,500` chars): Put ONLY `## Current Focus` and `## Verified Baseline`.
4. **`20_active/contracts.json`**: Put exact paths, local ports, test commands, and frozen artifact hashes for zero-hallucination Route-A lookup (`pack --mode exact`).

### Step 5 — Wire the Target Project's Agent Protocol
Append the contents of [`templates/AGENTS_SNIPPET.md`](./templates/AGENTS_SNIPPET.md) into the target project's `AGENTS.md` (and/or `CLAUDE.md`), replacing command placeholders with the exact vault/config flags for that workspace.

### Step 6 — Run Mandatory Verification Checklist
Run all three commands and confirm zero errors:
```bash
ace-mem --config ace_memory.config.json vault-sync
ace-mem --config ace_memory.config.json pack --mode task --json
ace-mem --config ace_memory.config.json post-task --task "bootstrap-verify" --outcome pass --no-llm
```
Confirm:
- `vault-sync` returns `"ok": true`, `broken_wikilinks == []`, `nested_wikilink_bugs == []`, `ai_hanzi_violations == []`.
- `pack --mode task` returns `"ok": true` within budget.
- Report back to the user in the user's language with clickable paths to `01_Human_Gallery/00_Home.md` and `02_AI_MEMORY/00_AI_HUB.md`.

---

## Mode B: Operating the Daily Memory Loop (In Any Wired Project)

1. **Before coding**:
   ```bash
   ace-mem pack --domain <domain> --task <task_id>
   ```
   Use `--mode exact --query <key>` for exact paths/ports/commands, or `--mode history --query <kw>` to recall cold-archived milestones or retired rules.
2. **During complex multi-step tasks**:
   ```bash
   ace-mem scratch set <task_id> <key> "<value>"
   ```
3. **After finishing a task (always execute — zero polling)**:
   ```bash
   ace-mem post-task \
     --task "<short-english-summary>" \
     --outcome pass|fail \
     --domain <domain> \
     --log <optional-test-log> \
     --note "<optional-concrete-rule-with-exact-API-or-threshold>" \
     --close-task <task_id>
   ```

---

## Mode C: Contributing to `llm-ace-memory` Itself

1. Keep `src/ace_memory/` 100% Python 3.9+ stdlib (zero third-party pip packages).
2. Keep `vault_template/` completely empty of personal/project-specific rules.
3. Update both Chinese (`README.md`, `docs/*_CN.md` / `FORGETTING_POLICY.md`) and English (`README_EN.md`, `docs/ARCHITECTURE.md`, `docs/FORGETTING_POLICY_EN.md`) docs when changing behavior.
4. Run `python3 -m unittest discover -s tests -v` before committing.
