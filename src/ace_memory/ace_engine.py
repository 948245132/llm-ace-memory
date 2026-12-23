"""
Post-Task On-Demand ACE Memory Lifecycle Engine
===============================================
Implements:
  - File-System Memory Lifecycle (Organize -> Evolve -> Sustain) with
    **Active Cleanup & Merge > Unbounded Append**
  - ACE (Agentic Context Engineering) Incremental Delta Architecture:
      Generator -> Reflector -> Curator Delta Ops (ADD/VOTE/MERGE/RETIRE/PROMOTE)
      -> Deterministic Python Grow-and-Refine Merger (NEVER full-Playbook rewrite!)
  - Post-task on-demand execution (zero periodic polling daemon) + immediate Ollama VRAM unload
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import MemoryConfig
from .hub import (
    ace_battle_score,
    compile_compact_store,
    has_hanzi,
    infer_domains,
    infer_section,
    load_compact_rules,
    load_scratchpad,
    now_iso,
    parse_markdown_sections,
    read_text_safe,
    save_compact_rules,
    save_scratchpad,
    today_str,
)
from .llm_client import chat_json, check_backend_ready, unload_ollama_model


def _rule_tokens(txt: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]{3,}", txt.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def snapshot_backup(cfg: MemoryConfig, tag: str, paths: list[Path]) -> Path:
    """Create a rolling rollback snapshot before mutating memory files."""
    backups_dir = cfg.paths.backups_dir
    backups_dir.mkdir(parents=True, exist_ok=True)
    snap_dir = backups_dir / f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{tag}"
    snap_dir.mkdir(parents=True, exist_ok=True)
    for src in paths:
        if src.is_file():
            shutil.copy2(src, snap_dir / src.name)

    snaps = sorted(
        [d for d in backups_dir.iterdir() if d.is_dir() and not d.name.startswith("._")],
        key=lambda x: x.name,
    )
    while len(snaps) > cfg.max_rolling_backups:
        old = snaps.pop(0)
        shutil.rmtree(old, ignore_errors=True)
    return snap_dir


def append_receipt(
    cfg: MemoryConfig,
    action: str,
    ok: bool,
    summary: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg.paths.meta_dir.mkdir(parents=True, exist_ok=True)
    rec = {
        "ts": now_iso(),
        "action": action,
        "ok": ok,
        "summary": summary,
        "details": details or {},
    }
    with cfg.paths.receipts_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def _write_manager_status(cfg: MemoryConfig, state: str, **extra: Any) -> None:
    cfg.paths.meta_dir.mkdir(parents=True, exist_ok=True)
    prev: dict[str, Any] = {}
    if cfg.paths.status_json.is_file():
        try:
            prev = json.loads(cfg.paths.status_json.read_text(encoding="utf-8"))
        except Exception:
            pass
    prev.update({
        "trigger_mode": "post-task (on-demand, zero polling)",
        "state": state,
        "provider": cfg.llm_provider,
        "updated_at": now_iso(),
        **extra,
    })
    cfg.paths.status_json.write_text(json.dumps(prev, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ============================================================
# S0 Hygiene & Anti-Append-Only Active Frontier Slimming
# ============================================================

def cleanup_hygiene(cfg: MemoryConfig) -> dict[str, Any]:
    """Zero-LLM hygiene: remove ExFAT AppleDouble ._* files & audit budget/duplicates."""
    p = cfg.paths
    cleaned_ad = 0
    if p.vault_root.is_dir():
        for ad in list(p.vault_root.rglob("._*")):
            if ".obsidian" not in ad.parts:
                try:
                    ad.unlink()
                    cleaned_ad += 1
                except FileNotFoundError:
                    pass
                except Exception:
                    pass

    state_chars = len(read_text_safe(p.active_state))
    core_chars = len(read_text_safe(p.core_rules))
    rules = load_compact_rules(cfg, include_inactive=True)
    active_cnt = len([r for r in rules if str(r.get("state") or "active") in ("active", "partial-superseded")])
    seen: dict[str, int] = {}
    dup_ids: list[str] = []
    for r in rules:
        rid = str(r.get("id") or "")
        seen[rid] = seen.get(rid, 0) + 1
        if seen[rid] == 2:
            dup_ids.append(rid)

    details = {
        "core_chars": core_chars,
        "active_frontier_chars": state_chars,
        "frontier_over_cap": state_chars > cfg.active_frontier_max_chars,
        "active_playbook_rules": active_cnt,
        "duplicate_rule_ids": dup_ids,
        "appledouble_cleaned": cleaned_ad,
    }
    summary = (
        f"S0 hygiene: ActiveFrontier={state_chars}/{cfg.active_frontier_max_chars} chars, "
        f"ActiveRules={active_cnt}, cleaned_._*={cleaned_ad}"
    )
    append_receipt(cfg, "cleanup", True, summary, details)
    return {"ok": True, "summary": summary, **details}


def slim_memory(cfg: MemoryConfig) -> dict[str, Any]:
    """Active Cleanup > Unbounded Append:
    1. If Active Frontier exceeds cap, archive older sections verbatim to 99_cold/milestones_archive.md.
    2. Prune completed (`done`) or stale (`> scratchpad_stale_hours`) L1 Scratchpad tasks.
    """
    p = cfg.paths
    state_body = read_text_safe(p.active_state)
    archived_sections: list[str] = []

    if len(state_body) > cfg.active_frontier_max_chars:
        secs = parse_markdown_sections(state_body)
        header = next((s["body"] for s in secs if s["title"] == "__header__"), "# Active Frontier")
        body_secs = [s for s in secs if s["title"] != "__header__"]
        if len(body_secs) > 2:
            snapshot_backup(cfg, "slim_state", [p.active_state, p.cold_milestones])
            keep = body_secs[:2]
            move = body_secs[2:]
            cold_txt = (
                p.cold_milestones.read_text(encoding="utf-8")
                if p.cold_milestones.is_file()
                else "# Cold Milestones Archive\n\n"
            )
            for m in move:
                if m["title"] not in cold_txt:
                    cold_txt = cold_txt.rstrip() + "\n\n" + m["body"] + "\n"
                archived_sections.append(m["title"])
            p.cold_milestones.parent.mkdir(parents=True, exist_ok=True)
            p.cold_milestones.write_text(cold_txt, encoding="utf-8")

            today = today_str()
            new_state = "\n".join([
                "---",
                "id: l2-active-frontier",
                "type: active-frontier",
                f'scope: "{cfg.project_scope}"',
                "audience: ai",
                "status: active",
                f"lang: {'en' if cfg.ai_english_only else 'multi'}",
                f"verified_at: {today}",
                f'summary: "Active Frontier (auto-capped <= {cfg.active_frontier_max_chars} chars)"',
                "---",
                "",
                header,
                "",
                *[s["body"] + "\n" for s in keep],
                f"> Auto-archived {len(archived_sections)} older section(s) to [[milestones_archive]] (unlock via `--mode history`).",
                "",
            ])
            p.active_state.write_text(new_state, encoding="utf-8")

    # Prune done or stale L1 scratchpad tasks
    sp = load_scratchpad(cfg)
    tasks = sp.get("tasks") or {}
    now_dt = datetime.now(timezone.utc)
    pruned_tasks: list[str] = []
    for tid in list(tasks.keys()):
        t = tasks[tid]
        if t.get("status") == "done":
            pruned_tasks.append(tid)
            tasks.pop(tid, None)
            continue
        try:
            upd = datetime.fromisoformat(str(t.get("updated_at", ""))).astimezone(timezone.utc)
            if (now_dt - upd).total_seconds() / 3600.0 > cfg.scratchpad_stale_hours:
                pruned_tasks.append(tid)
                tasks.pop(tid, None)
        except Exception:
            pass
    if pruned_tasks:
        save_scratchpad(cfg, sp)

    new_chars = len(read_text_safe(p.active_state))
    summary = (
        f"Slim done: ActiveFrontier={new_chars} chars "
        f"(archived {len(archived_sections)} sections), pruned {len(pruned_tasks)} scratchpad task(s)"
    )
    details = {"active_chars": new_chars, "archived_sections": archived_sections, "pruned_tasks": pruned_tasks}
    append_receipt(cfg, "slim", True, summary, details)
    return {"ok": True, "summary": summary, **details}


# ============================================================
# Deterministic ACE Grow-and-Refine Delta Merger (0 LLM Cost)
# ============================================================

def apply_ace_deltas(
    all_rules: list[dict[str, Any]],
    votes: list[dict[str, Any]],
    delta_ops: list[dict[str, Any]],
    cfg: MemoryConfig,
    *,
    source_model: str = "ace-curator",
    task_ref: str = "post-task",
    today: str | None = None,
) -> dict[str, Any]:
    """Apply incremental ACE Delta Ops deterministically without EVER rewriting the full Playbook.

    Safety & Anti-Collapse Guards:
      - Optional pure-English enforcement (`cfg.ai_english_only`)
      - Jaccard similarity dedup (`>= dedup_jaccard_threshold`) turns duplicate ADD into `helpful+1`
      - Automatic retirement when `harmful >= auto_retire_harmful_min` and `harmful > helpful`
      - Hard same-domain + lexical overlap + anti-placeholder + compression guards on MERGE
      - Configurable `project_guard_terms` blocking project-specific rules from `global` promotion
    """
    date_str = today or today_str()
    by_id: dict[str, dict[str, Any]] = {str(r.get("id")): r for r in all_rules if r.get("id")}
    active_ids: set[str] = {
        str(r["id"])
        for r in all_rules
        if str(r.get("state") or "active").lower() in ("active", "partial-superseded")
    }

    applied_votes: list[dict[str, Any]] = []
    added_ids: list[str] = []
    deduped_to_votes: list[dict[str, Any]] = []
    applied_merges: list[dict[str, Any]] = []
    retired_ids: list[str] = []
    promoted_global: list[str] = []

    valid_scopes = {"global", cfg.project_scope}
    valid_sections = set(cfg.valid_sections)
    guard_terms = tuple(cfg.project_guard_terms)

    def _has_project_guard_term(txt: str) -> bool:
        low = txt.lower()
        return any(tok in low for tok in guard_terms)

    def _violates_lang(txt: str) -> bool:
        return cfg.ai_english_only and has_hanzi(txt)

    def _check_auto_retire(entry: dict[str, Any]) -> bool:
        h = int(entry.get("helpful", 0) or 0)
        x = int(entry.get("harmful", 0) or 0)
        if x >= cfg.auto_retire_harmful_min and x > h and entry.get("state") in ("active", "partial-superseded"):
            entry["state"] = "retired_harmful"
            active_ids.discard(entry["id"])
            retired_ids.append(entry["id"])
            return True
        return False

    # 1. Reflector Votes
    for v in votes or []:
        if not isinstance(v, dict):
            continue
        rid = str(v.get("id") or "")
        tag = str(v.get("tag") or "neutral").lower()
        if rid not in by_id or tag not in ("helpful", "harmful"):
            continue
        target = by_id[rid]
        target["hits"] = int(target.get("hits", 0) or 0) + 1
        if tag == "helpful":
            target["helpful"] = int(target.get("helpful", 0) or 0) + 1
        else:
            target["harmful"] = int(target.get("harmful", 0) or 0) + 1
            _check_auto_retire(target)
        applied_votes.append({"id": rid, "tag": tag})

    # 2. Curator Delta Ops (VOTE / ADD / MERGE / RETIRE / PROMOTE)
    bad_placeholders = {
        "merged-topic", "merged-rule", "merged", "merged-1", "merged-2",
        "merged-item", "ace-rule", "new-rule", "rule-1",
    }

    for op_obj in delta_ops or []:
        if not isinstance(op_obj, dict):
            continue
        op = str(op_obj.get("op") or "").upper()

        if op == "VOTE":
            rid = str(op_obj.get("id") or "")
            if rid not in by_id:
                continue
            target = by_id[rid]
            dh = int(op_obj.get("delta_helpful", 0) or 0)
            dx = int(op_obj.get("delta_harmful", 0) or 0)
            if dh > 0:
                target["helpful"] = int(target.get("helpful", 0) or 0) + min(dh, 1)
                target["hits"] = int(target.get("hits", 0) or 0) + 1
                applied_votes.append({"id": rid, "tag": "helpful"})
            if dx > 0:
                target["harmful"] = int(target.get("harmful", 0) or 0) + min(dx, 1)
                target["hits"] = int(target.get("hits", 0) or 0) + 1
                _check_auto_retire(target)
                applied_votes.append({"id": rid, "tag": "harmful"})

        elif op == "ADD":
            rule_txt = re.sub(r"\s+", " ", str(op_obj.get("rule") or "")).strip()
            if not rule_txt or len(rule_txt) < 24 or len(rule_txt) > 210 or _violates_lang(rule_txt):
                continue
            doms = [str(d).lower() for d in (op_obj.get("domains") or infer_domains(rule_txt, cfg))[:3] if str(d).strip()]
            doms = doms or ["general"]
            sec = str(op_obj.get("section") or "").lower()
            if sec not in valid_sections:
                sec = infer_section("", rule_txt)
            scope = str(op_obj.get("scope") or cfg.project_scope)
            if scope not in valid_scopes:
                scope = cfg.project_scope
            if scope == "global" and _has_project_guard_term(rule_txt):
                scope = cfg.project_scope

            # Grow-and-Refine Deduplication: near-duplicate in overlapping domain reinforces existing bullet
            new_toks = _rule_tokens(rule_txt)
            best_sim = 0.0
            best_cand: dict[str, Any] | None = None
            for aid in active_ids:
                cand = by_id[aid]
                if not (set(doms) & set(cand.get("domains") or ["general"])):
                    continue
                sim = _jaccard(new_toks, _rule_tokens(str(cand.get("rule", ""))))
                if sim > best_sim:
                    best_sim = sim
                    best_cand = cand

            if best_cand is not None and best_sim >= cfg.dedup_jaccard_threshold:
                best_cand["helpful"] = int(best_cand.get("helpful", 0) or 0) + 1
                best_cand["hits"] = int(best_cand.get("hits", 0) or 0) + 1
                deduped_to_votes.append({"matched_id": best_cand["id"], "jaccard": round(best_sim, 3)})
                continue

            slug = re.sub(r"[^a-z0-9]+", "-", doms[0]).strip("-") or "gen"
            seq = sum(1 for r in all_rules if str(r.get("id", "")).startswith(f"ACE-{slug}-")) + 1
            new_id = f"ACE-{slug}-{seq:03d}"
            while new_id in by_id:
                seq += 1
                new_id = f"ACE-{slug}-{seq:03d}"

            new_entry = {
                "id": new_id,
                "section": sec,
                "scope": scope,
                "domains": doms,
                "state": "active",
                "helpful": 1,
                "harmful": 0,
                "hits": 1,
                "valid_from": date_str,
                "rule": rule_txt,
                "ref": f"ace:{task_ref[:60]}",
                "compacted_by": source_model,
            }
            all_rules.append(new_entry)
            by_id[new_id] = new_entry
            active_ids.add(new_id)
            added_ids.append(new_id)

        elif op == "MERGE":
            sids = list(dict.fromkeys(str(x) for x in (op_obj.get("source_ids") or []) if str(x) in active_ids))
            mid = re.sub(r"[^A-Za-z0-9_\-]", "", str(op_obj.get("merged_id") or ""))[:40]
            mrule = re.sub(r"\s+", " ", str(op_obj.get("merged_rule") or "")).strip()
            if (
                len(sids) < 2
                or not mid
                or mid.lower() in bad_placeholders
                or not mrule
                or len(mrule) > 210
                or mid in by_id
                or _violates_lang(mrule)
            ):
                continue

            # Guard 1: Hard Same-Domain Intersection
            common_doms = set.intersection(*(set(by_id[s].get("domains") or ["general"]) for s in sids))
            if not common_doms:
                continue

            # Guard 2: Minimum Lexical Overlap
            tok_sets = [_rule_tokens(str(by_id[s].get("rule", ""))) for s in sids]
            inter = set.intersection(*tok_sets) if tok_sets else set()
            union = set.union(*tok_sets) if tok_sets else set()
            if not union or (len(inter) / len(union)) < cfg.merge_min_jaccard:
                continue

            # Guard 3: Strict Compression
            orig_len = sum(len(str(by_id[s].get("rule", ""))) for s in sids)
            if len(mrule) >= orig_len:
                continue

            sum_h = sum(int(by_id[s].get("helpful", 0) or 0) for s in sids)
            sum_x = sum(int(by_id[s].get("harmful", 0) or 0) for s in sids)
            sum_hits = sum(int(by_id[s].get("hits", 0) or 0) for s in sids)
            refs = []
            for s in sids:
                by_id[s]["state"] = f"merged_into:{mid}"
                refs.append(str(by_id[s].get("ref", "")))
                active_ids.discard(s)

            sec = str(op_obj.get("section") or "").lower()
            if sec not in valid_sections:
                sec = infer_section(mid, mrule)
            mscope = str(op_obj.get("scope") or "global")
            if mscope not in valid_scopes or (mscope == "global" and _has_project_guard_term(mrule)):
                mscope = cfg.project_scope

            new_entry = {
                "id": mid,
                "section": sec,
                "scope": mscope,
                "domains": sorted(common_doms),
                "state": "active",
                "helpful": sum_h,
                "harmful": sum_x,
                "hits": sum_hits,
                "valid_from": date_str,
                "rule": mrule,
                "ref": "; ".join(r for r in refs if r)[:160],
                "merged_from": sids,
                "compacted_by": source_model,
            }
            all_rules.append(new_entry)
            by_id[mid] = new_entry
            active_ids.add(mid)
            applied_merges.append({"merged_id": mid, "source_ids": sids, "saved_chars": orig_len - len(mrule)})

        elif op == "RETIRE":
            rid = str(op_obj.get("id") or "")
            if rid in active_ids and not rid.lower().startswith("core"):
                by_id[rid]["state"] = "retired"
                active_ids.discard(rid)
                retired_ids.append(rid)

        elif op == "PROMOTE":
            rid = str(op_obj.get("id") or "")
            if rid in active_ids and by_id[rid].get("scope") != "global":
                if not _has_project_guard_term(str(by_id[rid].get("rule", ""))):
                    by_id[rid]["scope"] = "global"
                    promoted_global.append(rid)

    changed = bool(applied_votes or added_ids or deduped_to_votes or applied_merges or retired_ids or promoted_global)
    return {
        "changed": changed,
        "votes": applied_votes,
        "added": added_ids,
        "deduped_to_votes": deduped_to_votes,
        "merges": applied_merges,
        "retired": retired_ids,
        "promoted_global": promoted_global,
    }


# ============================================================
# LLM Reflector + Curator Delta Pass
# ============================================================

def run_ace_reflect_curate(
    cfg: MemoryConfig,
    *,
    task_label: str,
    outcome: str,
    domain: str,
    env_feedback: str,
    used_ids: list[str],
    note: str,
    model: str,
    keep_alive: str = "0",
    apply: bool = True,
) -> dict[str, Any]:
    """Run one Reflector + Curator Delta pass and merge via deterministic Python Grow-and-Refine."""
    all_rules = load_compact_rules(cfg, include_inactive=True)
    active = [r for r in all_rules if str(r.get("state") or "active") in ("active", "partial-superseded")]
    by_id = {str(r["id"]): r for r in all_rules if r.get("id")}

    used_view = [
        {"id": rid, "section": by_id[rid].get("section", "strategy"), "rule": by_id[rid].get("rule", "")}
        for rid in used_ids
        if rid in by_id
    ]
    domain_pool = [
        {
            "id": r["id"],
            "section": r.get("section", "strategy"),
            "domains": r.get("domains", []),
            "H": r.get("helpful", 0),
            "X": r.get("harmful", 0),
            "rule": str(r.get("rule", ""))[:150],
        }
        for r in sorted(active, key=ace_battle_score, reverse=True)
        if (not domain) or (domain in [str(d).lower() for d in (r.get("domains") or [])])
    ][:14]

    lang_rule = (
        "Output strictly pure ASCII English (ZERO Chinese/Hanzi characters)."
        if cfg.ai_english_only
        else "Keep rules concise and machine-friendly."
    )

    prompt = (
        "You are an ACE (Agentic Context Engineering) Reflector + Curator maintaining a structured engineering Playbook.\n"
        f"Analyze the completed task execution feedback below and output ONLY a compact JSON object ({lang_rule}):\n"
        '{"root_cause":"one concrete sentence with exact API/threshold if failed",'
        '"votes":[{"id":"RuleID","tag":"helpful|harmful|neutral"}],'
        f'"delta_ops":[{{"op":"ADD","section":"pitfall|strategy|contract|verify","scope":"global|{cfg.project_scope}","domains":["domain"],"rule":"concrete rule 30..180 chars with exact API/number"}},'
        '{"op":"MERGE","source_ids":["ID1","ID2"],"merged_id":"Merged-<ShortTopic>","section":"pitfall","scope":"global","domains":["shared"],"merged_rule":"shorter lossless rule"}]}\n'
        "Strict ACE anti-collapse rules:\n"
        "1. NEVER rewrite the whole Playbook. Emit ONLY minimal incremental delta_ops (0..2 ADD, 0..1 MERGE).\n"
        "2. Anti-Brevity-Bias: ADD rules MUST retain concrete API names, thresholds, file paths, or error triggers. Never emit generic platitudes.\n"
        "3. If outcome=='pass' and no new lesson/error occurred, delta_ops may be empty [] (only emit helpful votes on used_rules).\n"
        "4. Only vote on IDs appearing in USED_RULES. Only MERGE 2+ genuinely redundant same-domain rules from EXISTING_DOMAIN_PLAYBOOK.\n"
        f"5. {lang_rule}\n\n"
        f"TASK: {task_label}\n"
        f"OUTCOME: {outcome}\n"
        f"DOMAIN: {domain or 'general'}\n"
        f"EXPLICIT_NOTE: {note or 'none'}\n"
        f"USED_RULES: {json.dumps(used_view, ensure_ascii=cfg.ai_english_only)}\n"
        f"ENV_FEEDBACK_LOG:\n{env_feedback[:3200] if env_feedback else '(no error log)'}\n\n"
        f"EXISTING_DOMAIN_PLAYBOOK:\n{json.dumps(domain_pool, ensure_ascii=cfg.ai_english_only)}"
    )

    sys_prompt = (
        "Output valid compact ACE Delta JSON only. Never invent rule IDs. "
        + ("Pure ASCII English only; zero Chinese characters." if cfg.ai_english_only else "")
    )
    parsed, elapsed_ms = chat_json(
        cfg,
        model=model,
        system_prompt=sys_prompt,
        user_prompt=prompt,
        keep_alive=keep_alive,
    )

    votes = parsed.get("votes") if isinstance(parsed.get("votes"), list) else []
    delta_ops = parsed.get("delta_ops") if isinstance(parsed.get("delta_ops"), list) else []
    root_cause = str(parsed.get("root_cause") or "").strip()
    if cfg.ai_english_only:
        root_cause = re.sub(r"[\u4e00-\u9fff]+", " ", root_cause).strip()
    root_cause = root_cause[:160]

    merge_res: dict[str, Any] = {
        "changed": False,
        "votes": [],
        "added": [],
        "deduped_to_votes": [],
        "merges": [],
        "retired": [],
        "promoted_global": [],
    }
    if apply:
        snapshot_backup(cfg, "ace_delta", [cfg.paths.rules_jsonl])
        merge_res = apply_ace_deltas(all_rules, votes, delta_ops, cfg, source_model=model, task_ref=task_label)
        if merge_res["changed"]:
            save_compact_rules(cfg, all_rules)
            compile_compact_store(cfg)

    return {
        "ok": True,
        "model": model,
        "elapsed_ms": elapsed_ms,
        "root_cause": root_cause,
        **merge_res,
    }


# ============================================================
# Post-Task On-Demand Entrypoint (Zero Polling)
# ============================================================

def run_post_task(
    cfg: MemoryConfig,
    *,
    task_label: str = "completed-task",
    outcome: str = "pass",
    domain: str = "",
    log_path: str = "",
    used_ids_csv: str = "",
    note: str = "",
    global_scope: bool = False,
    close_task: str = "",
    model_override: str = "auto",
    no_llm: bool = False,
    unload_after: bool | None = None,
) -> dict[str, Any]:
    """Execute the full post-task ACE memory closure cycle on demand."""
    p = cfg.paths
    dom = (domain or "").strip().lower()
    out_state = (outcome or "pass").strip().lower()

    # 1. Harvest used Playbook IDs from CLI + L1 scratchpad, then mark task done
    used_ids: list[str] = [x.strip() for x in (used_ids_csv or "").split(",") if x.strip()]
    if close_task:
        sp = load_scratchpad(cfg)
        t_obj = (sp.get("tasks") or {}).get(close_task)
        if t_obj:
            for rid in t_obj.get("_packed_rule_ids") or []:
                if rid not in used_ids:
                    used_ids.append(str(rid))
            t_obj["status"] = "done"
            t_obj["updated_at"] = now_iso()
            save_scratchpad(cfg, sp)

    # 2. Read objective execution feedback log if provided
    env_feedback = ""
    if log_path and Path(log_path).expanduser().is_file():
        raw_log = Path(log_path).expanduser().read_text(encoding="utf-8", errors="replace")
        env_feedback = raw_log[-3500:]
        if out_state == "pass" and re.search(
            r"\b(SCRIPT ERROR|PARSE ERROR|ASSERTION FAILED|Traceback|FAILED|AssertionError)\b",
            env_feedback,
        ):
            out_state = "fail"

    # 3. Choose Reflector/Curator model (auto: fail -> reflector_model, pass -> fast_model)
    if model_override and model_override != "auto":
        model = model_override
    else:
        model = cfg.reflector_model if out_state == "fail" else cfg.fast_model

    should_unload = cfg.unload_after_post_task if unload_after is None else unload_after
    _write_manager_status(cfg, "running_ace_post_task", model=model, last_task=task_label)

    # 4. Apply explicit --note deterministically via Grow-and-Refine ADD
    explicit_add: dict[str, Any] | None = None
    clean_note = (note or "").strip()
    if clean_note and not (cfg.ai_english_only and has_hanzi(clean_note)):
        all_r = load_compact_rules(cfg, include_inactive=True)
        snapshot_backup(cfg, "explicit_note", [p.rules_jsonl])
        explicit_add = apply_ace_deltas(
            all_r,
            [],
            [{
                "op": "ADD",
                "scope": "global" if global_scope else cfg.project_scope,
                "domains": [dom] if dom else infer_domains(clean_note, cfg),
                "rule": clean_note,
            }],
            cfg,
            source_model="explicit-note",
            task_ref=task_label,
        )
        if explicit_add["changed"]:
            save_compact_rules(cfg, all_r)

    # 5. S0 Organize + Slim + Compact (0 LLM cost)
    cleanup_res = cleanup_hygiene(cfg)
    slim_res = slim_memory(cfg)
    compile_compact_store(cfg)

    # 6. On-demand ACE Reflector + Curator Delta Pass
    ace_res: dict[str, Any] = {}
    llm_note = "llm_skipped"
    if not no_llm:
        ready, reason = check_backend_ready(cfg)
        if ready:
            try:
                ace_res = run_ace_reflect_curate(
                    cfg,
                    task_label=task_label,
                    outcome=out_state,
                    domain=dom,
                    env_feedback=env_feedback,
                    used_ids=used_ids,
                    note=clean_note,
                    model=model,
                    keep_alive="0" if should_unload else "2m",
                    apply=True,
                )
                llm_note = (
                    f"ACE({model},{round(ace_res['elapsed_ms']/1000,1)}s): "
                    f"+{len(ace_res['added'])} add, {len(ace_res['votes'])} votes, "
                    f"{len(ace_res['deduped_to_votes'])} dedup, {len(ace_res['merges'])} merge, "
                    f"{len(ace_res['retired'])} retire"
                )
            except Exception as exc:
                llm_note = f"ACE_error({exc})"
            finally:
                if should_unload and cfg.llm_provider == "ollama":
                    unload_ollama_model(cfg, model)
                    llm_note += " [vram=0GB]"
        else:
            llm_note = f"backend_unavailable ({reason})"

    summary = f"post-task[{out_state}|{task_label[:42]}]: {llm_note}"
    _write_manager_status(
        cfg,
        "standby_on_demand",
        model=model,
        last_task=task_label,
        last_outcome=out_state,
        last_cycle_ts=now_iso(),
        last_summary=summary,
        last_ace=ace_res,
    )
    append_receipt(
        cfg,
        "post-task",
        True,
        summary,
        {
            "task": task_label,
            "outcome": out_state,
            "domain": dom,
            "used_ids": used_ids,
            "ace": ace_res,
            "explicit_add": explicit_add,
        },
    )

    from .vault_sync import sync_obsidian_vault

    sync_res = sync_obsidian_vault(cfg, force=False)
    return {
        "ok": bool(sync_res.get("ok")),
        "summary": summary,
        "outcome": out_state,
        "cleanup": cleanup_res,
        "slim": slim_res,
        "explicit_add": explicit_add,
        "ace": ace_res,
        "sync": sync_res,
    }
