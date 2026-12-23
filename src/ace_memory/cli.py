"""Unified CLI for llm-ace-memory (`ace-mem` / `python3 -m ace_memory`)."""

from __future__ import annotations

import argparse
import json
import sys

from .ace_engine import cleanup_hygiene, run_post_task, slim_memory
from .config import load_config
from .hub import (
    compile_compact_store,
    get_status,
    init_vault,
    pack_context,
    scratchpad_op,
    search_memory,
    vote_rule,
)
from .vault_sync import sync_obsidian_vault


def _print_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ace-mem",
        description="4-Layer LLM Context & ACE Memory Management System (2-Partition Obsidian Vault)",
    )
    p.add_argument("--config", default="", help="Path to ace_memory.config.json")
    p.add_argument("--vault", default="", help="Override vault root directory")

    sub = p.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize a clean empty 2-partition Obsidian vault skeleton")
    p_init.add_argument("--lang", choices=["en", "zh"], default=None, help="Human Gallery starter language (en or zh; AI memory stays English)")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing template files")

    sub.add_parser("status", help="Inspect 4-layer memory health, sizes, and budgets")
    sub.add_parser("compact", help="Rebuild 00_AI_INDEX.json and ensure compact store files exist")

    p_pack = sub.add_parser("pack", help="3-Route Context Assembler (exact | task | history)")
    p_pack.add_argument("--mode", choices=["task", "exact", "history"], default="task")
    p_pack.add_argument("--domain", default="", help="Optional domain filter (e.g. backend, frontend, testing)")
    p_pack.add_argument("--task", default="", help="Optional L1 Scratchpad task_id to inject & track packed rule IDs")
    p_pack.add_argument("--sections", default="", help="Comma-separated active_state.md section keywords")
    p_pack.add_argument("--query", default="", help="Optional keyword filter")
    p_pack.add_argument("--budget", type=int, default=None, help="Hard character budget (fails closed on overflow)")
    p_pack.add_argument("--json", action="store_true", help="Emit full structured JSON payload")

    p_sc = sub.add_parser("scratch", help="L1 Working Memory Task Scratchpad (single JSON)")
    p_sc.add_argument("action", choices=["set", "get", "list", "done", "clear", "prune"])
    p_sc.add_argument("task_id", nargs="?", default="")
    p_sc.add_argument("key", nargs="?", default="")
    p_sc.add_argument("value", nargs="?", default="")
    p_sc.add_argument("--max-hours", type=float, default=None)

    p_vote = sub.add_parser("vote", help="Record ACE helpful/harmful battle score on a Playbook rule ID")
    p_vote.add_argument("rule_id", help="Target rule ID in rules_compact.jsonl")
    p_vote.add_argument("--harmful", action="store_true", help="Record harmful (+1); auto-retires at threshold")

    p_sr = sub.add_parser("search", help="Zero-VRAM hybrid exact + in-memory FTS5 trigram search")
    p_sr.add_argument("query", help="Search keyword or identifier")
    p_sr.add_argument("--tier", choices=["all", "core", "working", "archive", "human"], default="all")
    p_sr.add_argument("--limit", type=int, default=8)
    p_sr.add_argument("--include-superseded", action="store_true")

    sub.add_parser("slim", help="Anti-append-only slimming of Active Frontier & L1 Scratchpad")
    sub.add_parser("cleanup", help="S0 zero-VRAM hygiene (remove ._* AppleDouble files & audit duplicates)")

    p_pt = sub.add_parser("post-task", help="Post-task on-demand ACE Reflector + Curator Delta closure (zero polling)")
    p_pt.add_argument("--task", default="completed-task", help="Short summary of the finished task")
    p_pt.add_argument("--outcome", choices=["pass", "fail", "partial"], default="pass")
    p_pt.add_argument("--domain", default="", help="Optional domain tag")
    p_pt.add_argument("--log", default="", help="Optional execution/test log path for ACE Reflector")
    p_pt.add_argument("--used-ids", default="", help="Comma-separated Playbook rule IDs used during task")
    p_pt.add_argument("--note", default="", help="Optional distilled rule to add deterministically")
    p_pt.add_argument("--global-scope", action="store_true", help="Mark --note as cross-project global")
    p_pt.add_argument("--close-task", default="", help="L1 Scratchpad task_id to close & harvest _packed_rule_ids")
    p_pt.add_argument("--model", default="auto", help="Override model (default: auto fast/reflector routing)")
    p_pt.add_argument("--no-llm", action="store_true", help="Run S0 cleanup/slim/compact/sync without LLM call")
    p_pt.add_argument("--keep-warm", action="store_true", help="Do not unload Ollama VRAM after run")

    p_vs = sub.add_parser("vault-sync", help="Sync 2-partition Obsidian vault, enrich wikilinks, and validate")
    p_vs.add_argument("--dry-run", action="store_true")
    p_vs.add_argument("--force", action="store_true")
    p_vs.add_argument("--no-enrich-human", action="store_true")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cfg = load_config(config_path=args.config or None, vault_override=args.vault or None)

    if args.cmd == "init":
        res = init_vault(cfg, force=args.force, lang=args.lang)
        _print_json(res)
        return 0 if res.get("ok") else 1

    if args.cmd == "status":
        _print_json(get_status(cfg))
        return 0

    if args.cmd == "compact":
        idx = compile_compact_store(cfg)
        _print_json({"ok": True, "index_path": str(cfg.paths.ai_index), **idx})
        return 0

    if args.cmd == "pack":
        res = pack_context(
            cfg,
            mode=args.mode,
            domain=args.domain,
            task_id=args.task,
            sections=args.sections,
            query=args.query,
            budget=args.budget,
        )
        if not res.get("ok"):
            _print_json(res)
            return 2
        if args.json:
            _print_json(res)
        else:
            print(res["prompt_context"])
        return 0

    if args.cmd == "scratch":
        res = scratchpad_op(
            cfg,
            action=args.action,
            task_id=args.task_id,
            key=args.key,
            value=args.value,
            max_hours=args.max_hours,
        )
        _print_json(res)
        return 0 if res.get("ok") else 1

    if args.cmd == "vote":
        res = vote_rule(cfg, args.rule_id, harmful=args.harmful)
        _print_json(res)
        return 0 if res.get("ok") else 1

    if args.cmd == "search":
        hits = search_memory(
            cfg,
            args.query,
            tier=args.tier,
            limit=args.limit,
            include_superseded=args.include_superseded,
        )
        _print_json({"query": args.query, "tier": args.tier, "count": len(hits), "hits": hits})
        return 0

    if args.cmd == "slim":
        _print_json(slim_memory(cfg))
        return 0

    if args.cmd == "cleanup":
        _print_json(cleanup_hygiene(cfg))
        return 0

    if args.cmd == "post-task":
        res = run_post_task(
            cfg,
            task_label=args.task,
            outcome=args.outcome,
            domain=args.domain,
            log_path=args.log,
            used_ids_csv=args.used_ids,
            note=args.note,
            global_scope=args.global_scope,
            close_task=args.close_task,
            model_override=args.model,
            no_llm=args.no_llm,
            unload_after=False if args.keep_warm else None,
        )
        _print_json(res)
        return 0 if res.get("ok") else 1

    if args.cmd == "vault-sync":
        res = sync_obsidian_vault(
            cfg,
            dry_run=args.dry_run,
            force=args.force,
            enrich_human=not args.no_enrich_human,
        )
        _print_json(res)
        return 0 if res.get("ok") else 1

    return 2


if __name__ == "__main__":
    sys.exit(main())
