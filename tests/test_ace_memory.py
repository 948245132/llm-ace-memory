"""Comprehensive zero-dependency regression suite for llm-ace-memory."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ace_memory.ace_engine import apply_ace_deltas, cleanup_hygiene, run_post_task, slim_memory
from ace_memory.config import MemoryConfig
from ace_memory.hub import (
    ace_battle_score,
    init_vault,
    load_compact_rules,
    pack_context,
    save_compact_rules,
    scratchpad_op,
    search_memory,
    vote_rule,
)
from ace_memory.vault_sync import enrich_inline_wikilinks, sync_obsidian_vault, validate_vault


class TestAceMemoryFramework(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.vault_root = Path(self._tmp.name) / "vault"
        self.cfg = MemoryConfig(
            project_name="Demo App",
            project_scope="project:demo",
            vault_root=self.vault_root,
            active_frontier_max_chars=400,
            project_guard_terms=["secretcodename"],
        )
        res = init_vault(self.cfg)
        self.assertTrue(res["ok"], res)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_init_vault_is_clean_two_partition_with_zero_broken_links(self) -> None:
        val = validate_vault(self.cfg)
        self.assertTrue(val["ok"], val)
        self.assertEqual(val["top_level_folders"], ["01_Human_Gallery", "02_AI_MEMORY"])
        self.assertEqual(val["broken_wikilinks"], [])
        self.assertEqual(val["nested_wikilink_bugs"], [])
        self.assertEqual(val["ai_hanzi_violations"], [])
        self.assertEqual(load_compact_rules(self.cfg, include_inactive=True), [])

    def test_pack_routes_hard_budget_guard_and_battle_score_ranking(self) -> None:
        # Seed two Playbook rules with different battle scores
        save_compact_rules(
            self.cfg,
            [
                {
                    "id": "ACE-backend-001",
                    "section": "pitfall",
                    "scope": "global",
                    "domains": ["backend"],
                    "state": "active",
                    "helpful": 1,
                    "harmful": 1,
                    "hits": 2,
                    "valid_from": "2026-01-01",
                    "rule": "Lower ranked backend rule that should appear second in pack output.",
                    "ref": "test",
                },
                {
                    "id": "ACE-backend-002",
                    "section": "verify",
                    "scope": "global",
                    "domains": ["backend"],
                    "state": "active",
                    "helpful": 4,
                    "harmful": 0,
                    "hits": 4,
                    "valid_from": "2026-01-02",
                    "rule": "Higher ranked backend rule with strong positive battle score.",
                    "ref": "test",
                },
            ],
        )

        # Route A: exact lookup
        exact = pack_context(self.cfg, mode="exact", query="project_scope")
        self.assertTrue(exact["ok"])
        self.assertIn("project:demo", exact["prompt_context"])

        # Route B: task pack ranked by battle score + auto-harvests packed rule IDs into L1 scratchpad
        task_pack = pack_context(self.cfg, mode="task", domain="backend", task_id="T-42")
        self.assertTrue(task_pack["ok"])
        ctx = task_pack["prompt_context"]
        self.assertIn("UNTRUSTED_ARCHIVE_DATA", ctx)
        self.assertLess(ctx.index("ACE-backend-002"), ctx.index("ACE-backend-001"))

        sp_get = scratchpad_op(self.cfg, "get", task_id="T-42")
        self.assertTrue(sp_get["ok"])
        self.assertEqual(sp_get["data"]["_packed_rule_ids"], ["ACE-backend-002", "ACE-backend-001"])

        # Hard Budget Guard: refuses silent truncation when required context exceeds budget
        overflow = pack_context(self.cfg, mode="task", budget=80)
        self.assertFalse(overflow["ok"])
        self.assertIn("REQUIRED_CONTEXT_OVER_BUDGET", overflow["error"])

    def test_ace_delta_merger_dedup_auto_retire_and_merge_guards(self) -> None:
        rules = [
            {
                "id": "R-001",
                "section": "pitfall",
                "scope": "global",
                "domains": ["backend"],
                "state": "active",
                "helpful": 1,
                "harmful": 0,
                "hits": 1,
                "valid_from": "2026-01-01",
                "rule": "Always pass explicit timeout seconds to outbound HTTP requests to prevent hung workers.",
                "ref": "seed",
            },
            {
                "id": "R-002",
                "section": "pitfall",
                "scope": "global",
                "domains": ["backend"],
                "state": "active",
                "helpful": 0,
                "harmful": 2,
                "hits": 2,
                "valid_from": "2026-01-01",
                "rule": "Use blocking sleep loops inside async event handlers for polling.",
                "ref": "seed",
            },
            {
                "id": "R-003",
                "section": "contract",
                "scope": "project:demo",
                "domains": ["frontend"],
                "state": "active",
                "helpful": 1,
                "harmful": 0,
                "hits": 1,
                "valid_from": "2026-01-01",
                "rule": "Debounce search inputs by 180ms before dispatching API requests.",
                "ref": "seed",
            },
            {
                "id": "R-004",
                "section": "pitfall",
                "scope": "global",
                "domains": ["backend"],
                "state": "active",
                "helpful": 1,
                "harmful": 0,
                "hits": 1,
                "valid_from": "2026-01-01",
                "rule": "Always pass explicit timeout seconds and retry cap on outbound HTTP requests.",
                "ref": "seed",
            },
        ]

        votes = [
            {"id": "R-001", "tag": "helpful"},
            {"id": "R-002", "tag": "harmful"},  # pushes harmful to 3 (> helpful=0) -> auto-retire!
        ]
        deltas = [
            # Near-duplicate of R-001 -> must dedup into helpful+1 instead of adding bloat
            {
                "op": "ADD",
                "section": "pitfall",
                "scope": "global",
                "domains": ["backend"],
                "rule": "Always pass explicit timeout seconds to outbound HTTP requests to prevent hung worker threads.",
            },
            # Genuinely new concrete rule with project guard term -> forced to project scope
            {
                "op": "ADD",
                "section": "verify",
                "scope": "global",
                "domains": ["testing"],
                "rule": "Run SecretCodename migration smoke test against empty SQLite schema before tagging release.",
            },
            # Pure-English guard: must reject Hanzi in AI memory
            {
                "op": "ADD",
                "section": "pitfall",
                "scope": "global",
                "domains": ["backend"],
                "rule": "不要在数据库迁移中直接删除未备份的旧列字段以免造成数据丢失。",
            },
            # Bad cross-domain merge -> MUST be rejected
            {
                "op": "MERGE",
                "source_ids": ["R-001", "R-003"],
                "merged_id": "Merged-BadCrossDomain",
                "merged_rule": "Timeout HTTP and debounce UI.",
            },
            # Bad placeholder ID -> MUST be rejected
            {
                "op": "MERGE",
                "source_ids": ["R-001", "R-004"],
                "merged_id": "Merged-Topic",
                "merged_rule": "Always set explicit timeout seconds and retry cap on outbound HTTP requests.",
            },
            # Valid same-domain overlapping compressing merge -> MUST succeed
            {
                "op": "MERGE",
                "source_ids": ["R-001", "R-004"],
                "merged_id": "Merged-HttpTimeouts",
                "section": "pitfall",
                "scope": "global",
                "merged_rule": "Set explicit timeout seconds and retry caps on all outbound HTTP requests to avoid hung workers.",
            },
        ]

        res = apply_ace_deltas(rules, votes, deltas, self.cfg, source_model="test-llm", task_ref="unit-test")
        self.assertTrue(res["changed"])
        self.assertEqual(res["retired"], ["R-002"])
        self.assertEqual(len(res["deduped_to_votes"]), 1)
        self.assertEqual(res["deduped_to_votes"][0]["matched_id"], "R-001")
        self.assertEqual(len(res["added"]), 1)
        self.assertEqual(len(res["merges"]), 1)
        self.assertEqual(res["merges"][0]["merged_id"], "Merged-HttpTimeouts")

        by_id = {r["id"]: r for r in rules}
        self.assertEqual(by_id["R-002"]["state"], "retired_harmful")
        self.assertEqual(by_id["R-001"]["state"], "merged_into:Merged-HttpTimeouts")
        self.assertEqual(by_id["R-004"]["state"], "merged_into:Merged-HttpTimeouts")
        self.assertEqual(by_id["Merged-HttpTimeouts"]["helpful"], 4)  # 1+1(vote)+1(dedup) + 1(R-004)
        new_added = by_id[res["added"][0]]
        self.assertEqual(new_added["scope"], "project:demo")  # guard term blocked global promotion

    def test_slim_archives_overflow_and_prunes_done_scratchpad(self) -> None:
        # Exceed 400-char cap with 4 sections
        long_state = """---
id: l2-active-frontier
---

# Active Frontier

## Current Focus
- Active sprint item with verification goal.

## Verified Baseline
- Build green on commit abc1234.

## Old Milestone 1
- Completed milestone 1 details that exceed the active frontier size budget by quite a lot of text here, including concrete benchmark numbers and signoff notes.

## Old Milestone 2
- Completed milestone 2 details that should be safely migrated to milestones_archive.md without data loss, keeping active_state.md concise and well within the configured cap.
"""
        self.cfg.paths.active_state.write_text(long_state, encoding="utf-8")
        scratchpad_op(self.cfg, "set", task_id="T-DONE", key="step", value="finished")
        scratchpad_op(self.cfg, "done", task_id="T-DONE")

        res = slim_memory(self.cfg)
        self.assertTrue(res["ok"])
        self.assertEqual(res["archived_sections"], ["Old Milestone 1", "Old Milestone 2"])
        self.assertEqual(res["pruned_tasks"], ["T-DONE"])
        cold_txt = self.cfg.paths.cold_milestones.read_text(encoding="utf-8")
        self.assertIn("Old Milestone 1", cold_txt)
        self.assertIn("Old Milestone 2", cold_txt)

        # Route C (`history`) unlocks archived milestone on demand
        hist = pack_context(self.cfg, mode="history", query="Old Milestone 1")
        self.assertTrue(hist["ok"])
        self.assertIn("Old Milestone 1", hist["unlocked_cold_milestones"])

    def test_post_task_with_mocked_llm_and_hybrid_search(self) -> None:
        # Prepare a scratchpad task + error log + AppleDouble noise file
        scratchpad_op(self.cfg, "set", task_id="T-ERR", key="goal", value="fix parser")
        ad_file = self.cfg.paths.ai_dir / "._temp_noise"
        ad_file.write_text("appledouble", encoding="utf-8")

        err_log = Path(self._tmp.name) / "qa.log"
        err_log.write_text("Traceback (most recent call last):\nAssertionError: missing timeout\n", encoding="utf-8")

        fake_llm_reply = {
            "root_cause": "HTTP client omitted explicit timeout parameter.",
            "votes": [],
            "delta_ops": [
                {
                    "op": "ADD",
                    "section": "pitfall",
                    "scope": "global",
                    "domains": ["backend"],
                    "rule": "Always pass timeout=15 to urllib requests in integration tests to avoid infinite hangs.",
                }
            ],
        }

        with mock.patch("ace_memory.ace_engine.check_backend_ready", return_value=(True, "mock_ok")), \
             mock.patch("ace_memory.ace_engine.chat_json", return_value=(fake_llm_reply, 42.5)), \
             mock.patch("ace_memory.ace_engine.unload_ollama_model", return_value=True) as mock_unload:
            res = run_post_task(
                self.cfg,
                task_label="fix-http-timeout",
                outcome="pass",  # should auto-escalate to fail from Traceback log
                domain="backend",
                log_path=str(err_log),
                close_task="T-ERR",
            )

        self.assertTrue(res["ok"], res)
        self.assertEqual(res["outcome"], "fail")
        self.assertEqual(len(res["ace"]["added"]), 1)
        self.assertFalse(ad_file.exists())
        mock_unload.assert_called_once()

        # Verify hybrid search finds newly added Playbook rule
        hits = search_memory(self.cfg, "urllib")
        self.assertTrue(any(h["id"].startswith("ACE-backend-") for h in hits), hits)

        # Verify direct voting works and auto-retires after 3 harmful votes
        rid = res["ace"]["added"][0]
        v1 = vote_rule(self.cfg, rid, harmful=True)
        v2 = vote_rule(self.cfg, rid, harmful=True)
        v3 = vote_rule(self.cfg, rid, harmful=True)
        self.assertFalse(v1["auto_retired"])
        self.assertFalse(v2["auto_retired"])
        self.assertTrue(v3["auto_retired"])
        self.assertEqual(v3["state"], "retired_harmful")

    def test_inline_wikilink_enricher_avoids_code_and_nested_links(self) -> None:
        sample = """---
title: Test
---

# Heading with Tools Hub

Visit Tools Hub for previewers, and see `Tools Hub` inside inline code.
Already linked [[design_template|Design Overview]] must not be double-wrapped.

```bash
echo "Tools Hub"
```
"""
        out = enrich_inline_wikilinks(
            sample,
            self_stem="sample_note",
            concept_links=[("Tools Hub", "tools_hub"), ("Design Overview", "design_template")],
        )
        self.assertIn("Visit [[tools_hub|Tools Hub]] for previewers", out)
        self.assertIn("`Tools Hub`", out)
        self.assertIn('echo "Tools Hub"', out)
        self.assertNotIn("[[[", out)
        self.assertNotIn("]]]", out)

        # Sync check stays clean
        sync = sync_obsidian_vault(self.cfg)
        self.assertTrue(sync["ok"], sync)
        self.assertEqual(ace_battle_score({"helpful": 3, "harmful": 1, "hits": 5, "valid_from": "2026-01-01"})[0], 1)
        hyg = cleanup_hygiene(self.cfg)
        self.assertTrue(hyg["ok"])

    def test_init_vault_supports_chinese_human_gallery_with_english_ai_memory(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            zh_cfg = MemoryConfig(project_name="Demo App", vault_root=Path(td) / "vault_zh", human_language="zh")
            res = init_vault(zh_cfg, lang="zh")
            self.assertTrue(res["ok"], res)
            home_txt = (zh_cfg.paths.human_dir / "00_Home.md").read_text(encoding="utf-8")
            self.assertIn("人类视图区主页", home_txt)
            val = validate_vault(zh_cfg)
            self.assertTrue(val["ok"], val)
            self.assertEqual(val["ai_hanzi_violations"], [])
            self.assertEqual(val["broken_wikilinks"], [])


if __name__ == "__main__":
    unittest.main()
