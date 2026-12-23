# Agent Memory Protocol Snippet (Drop-In for `AGENTS.md` / `CLAUDE.md` / System Prompts)

> Copy this section into your project's agent instructions to enable the 4-layer context & post-task ACE memory loop.

---

## Context & Memory Discipline (4-Layer + Post-Task ACE)

1. **Pre-Task Context Pack (Mandatory before non-trivial tasks)**
   - Assemble the exact task context (L0 Core + L2 Active Frontier + L1 Scratchpad + battle-score ranked L3 ACE Playbook):
     ```bash
     ace-mem pack --domain <domain> --task <task_id>
     ```
   - For exact paths, ports, endpoints, or frozen artifact contracts (zero prose, zero hallucination):
     ```bash
     ace-mem pack --mode exact --query <key>
     ```
   - To inspect cold-archived milestones or retired/superseded rules on demand:
     ```bash
     ace-mem pack --mode history --query <keyword>
     ```

2. **In-Task Ephemeral Working Memory (L1 Scratchpad)**
   - Store intermediate decisions, test results, or file checklists in the single-file scratchpad instead of polluting `active_state.md`:
     ```bash
     ace-mem scratch set <task_id> <key> "<value>"
     ```

3. **Post-Task ACE Closure (Triggered on completion — zero polling)**
   - Always close the task so the ACE Reflector + Curator can emit minimal Delta Ops (`ADD`/`VOTE`/`MERGE`/`RETIRE`), slim `active_state.md`, prune the scratchpad, unload local LLM VRAM, and sync the Obsidian vault:
     ```bash
     ace-mem post-task \
       --task "<short-english-summary>" \
       --outcome pass|fail \
       --domain <domain> \
       --log <optional-test-or-build-log> \
       --close-task <task_id>
     ```
   - If you already know an explicit high-signal rule, pass `--note "<concrete rule with exact API/threshold>"`.
   - For deterministic offline maintenance without calling an LLM, add `--no-llm`.

4. **Strict Anti-Collapse & Dual-Partition Rules**
   - **Never rewrite the full Playbook (`rules_compact.jsonl`)** — always evolve through atomic Delta Ops (`vote`, `post-task`, or `apply_ace_deltas`).
   - **Never mix audiences**: put human design docs and visualizers in `01_Human_Gallery/`, and keep machine-first AI memory in `02_AI_MEMORY/` (pure English by default).
   - **Never override L0 Core** (`10_core/core_rules.md`) with Archive/Playbook content.
