"""
2-Partition Obsidian Vault Sync, In-Body Wikilink Enricher & Validator
======================================================================
Maintains strict visual & semantic separation in Obsidian:
  1. `01_Human_Gallery/` — Human-readable docs, visuals & rich in-body [[wikilinks]].
  2. `02_AI_MEMORY/`     — Machine-first AI working memory & ACE Playbook projections
                           (pure English by default; 0 Hanzi enforced by validator).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from .config import MemoryConfig
from .hub import (
    ace_battle_score,
    compile_compact_store,
    has_hanzi,
    load_compact_rules,
    now_iso,
    today_str,
)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _yaml_block(fields: dict[str, Any]) -> str:
    lines = ["---"]
    for k, v in fields.items():
        if isinstance(v, list):
            items = ", ".join(json.dumps(str(x), ensure_ascii=False) for x in v)
            lines.append(f"{k}: [{items}]")
        elif isinstance(v, bool):
            lines.append(f"{k}: {'true' if v else 'false'}")
        elif isinstance(v, (int, float)):
            lines.append(f"{k}: {v}")
        else:
            s = str(v)
            if any(ch in s for ch in (":", "#", "[", "]", "{", "}", "\n", '"')) or not s:
                lines.append(f"{k}: {json.dumps(s, ensure_ascii=False)}")
            else:
                lines.append(f"{k}: {s}")
    lines.append("---")
    return "\n".join(lines) + "\n\n"


def enrich_inline_wikilinks(
    md: str,
    self_stem: str,
    concept_links: list[tuple[str, str]],
) -> str:
    """Safely weave in-body Obsidian [[Target|Alias]] links into prose lines.

    Strictly skips YAML frontmatter, headings, fenced code, inline code, URLs,
    existing [[...]] wikilinks, and markdown links [...](...). Links each target
    at most once per page so notes stay readable and never suffer nested `[[[` bugs.
    """
    if not concept_links:
        return md

    prefix = ""
    body = md
    if md.startswith("---\n"):
        end = md.find("\n---\n", 4)
        if end != -1:
            prefix = md[: end + 5]
            body = md[end + 5 :]

    ordered_links = sorted(concept_links, key=lambda pair: len(pair[0]), reverse=True)
    linked_targets: set[str] = set()
    for m in re.finditer(r"!?\[\[([^\]|#]+)", body):
        linked_targets.add(m.group(1).strip())

    out_lines: list[str] = []
    in_fence = False
    token_pat = re.compile(r"(!?\[\[[^\]]+\]\]|\[[^\]]+\]\([^)]+\)|`[^`\n]+`|https?://\S+)")

    for line in body.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            out_lines.append(line)
            continue
        if in_fence or line.startswith("#") or line.strip().startswith("|---"):
            out_lines.append(line)
            continue

        parts = token_pat.split(line)
        for i in range(0, len(parts), 2):
            seg = parts[i]
            if not seg:
                continue
            for phrase, target in ordered_links:
                target_stem = target.split("#", 1)[0]
                if not phrase or target_stem == self_stem or target_stem in linked_targets:
                    continue
                if phrase in seg:
                    seg = seg.replace(phrase, f"[[{target}|{phrase}]]", 1)
                    linked_targets.add(target_stem)
            parts[i] = seg
        out_lines.append("".join(parts))

    return prefix + "\n".join(out_lines) + ("\n" if md.endswith("\n") else "")


def build_graph_config(cfg: MemoryConfig) -> dict[str, Any]:
    """Generate a clean 2-cluster Obsidian Graph View color configuration."""
    h = cfg.human_partition
    a = cfg.ai_partition
    return {
        "collapse-filter": True,
        "search": "",
        "showTags": True,
        "showAttachments": False,
        "hideUnresolved": False,
        "showOrphans": True,
        "collapse-color-groups": False,
        "colorGroups": [
            {"query": f"path:{h}/00_Home", "color": {"a": 1, "rgb": 15906384}},
            {"query": f"path:{h}/01_Design_Docs", "color": {"a": 1, "rgb": 3718648}},
            {"query": f"path:{h}/02_Tools_and_Visualizers", "color": {"a": 1, "rgb": 3900150}},
            {"query": f"path:{a}/10_core", "color": {"a": 1, "rgb": 10896873}},
            {"query": f"path:{a}/20_active", "color": {"a": 1, "rgb": 6513638}},
            {"query": f"path:{a}/30_rules", "color": {"a": 1, "rgb": 5668018}},
            {"query": f"path:{a}/99_cold", "color": {"a": 1, "rgb": 8421504}},
        ],
        "collapse-display": False,
        "showArrow": True,
        "textFadeMultiplier": -1,
        "nodeSizeMultiplier": 1.1,
        "lineSizeMultiplier": 1.0,
        "collapse-forces": True,
        "centerStrength": 0.45,
        "repelStrength": 12,
        "linkStrength": 0.9,
        "linkDistance": 220,
        "scale": 1,
        "close": False,
    }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        ln = ln.strip()
        if ln:
            try:
                out.append(json.loads(ln))
            except Exception:
                pass
    return out


def _render_ai_managed_pages(cfg: MemoryConfig) -> dict[str, str]:
    p = cfg.paths
    today = today_str()
    ai_idx = compile_compact_store(cfg)
    all_rules = load_compact_rules(cfg, include_inactive=True)
    active_rules = [r for r in all_rules if str(r.get("state") or "active") in ("active", "partial-superseded")]
    cold_rules = [r for r in all_rules if str(r.get("state") or "active") not in ("active", "partial-superseded")]
    receipts = _load_jsonl(p.receipts_jsonl)

    mgr: dict[str, Any] = {}
    if p.status_json.is_file():
        try:
            mgr = json.loads(p.status_json.read_text(encoding="utf-8"))
        except Exception:
            pass

    def _clean_text(txt: str) -> str:
        s = str(txt).replace("|", "/")
        if cfg.ai_english_only:
            s = re.sub(r"[\u4e00-\u9fff]+", " ", s)
        return re.sub(r"\s+", " ", s).strip() or "ok"

    lang_tag = "en" if cfg.ai_english_only else "multi"
    mgr_state = mgr.get("state", "standby_on_demand")
    mgr_model = mgr.get("model", cfg.fast_model)
    mgr_task = _clean_text(mgr.get("last_task", "none"))
    mgr_outcome = mgr.get("last_outcome", "n/a")
    mgr_ts = mgr.get("last_cycle_ts", "not_run_yet")
    mgr_note = _clean_text(mgr.get("last_summary", "post-task on-demand trigger; auto-unloads VRAM"))

    idx_kb = round(p.ai_index.stat().st_size / 1024, 1) if p.ai_index.is_file() else 0.0
    pages: dict[str, str] = {}

    # 1. 00_AI_HUB.md
    pages[f"{cfg.ai_partition}/00_AI_HUB.md"] = _yaml_block({
        "id": "ai-memory-hub",
        "type": "ai-hub",
        "audience": "ai",
        "status": "active",
        "lang": lang_tag,
        "cues": ["ai-memory", "core", "active-frontier", "scratchpad", "playbook", "post-task"],
        "verified_at": today,
        "summary": "Machine-first AI working memory hub: 4 layers, 3-route packer, post-task ACE Delta evolution",
    }) + f"""# 02 · AI Working Memory Hub (Post-Task Autonomous ACE Engine)

> **Human Gallery**: [[00_Home|{cfg.human_partition}]] | **Language Mode**: `{lang_tag}`  
> **Trigger Policy**: **Post-task on-demand** (`ace-mem post-task`, zero polling daemon).

---

## 1. Fast Machine Read Order

| Tier | Primary File | Size / Count | Purpose & Wikilinks |
|---|---|---:|---|
| **Index** | `00_AI_INDEX.json` | `{idx_kb} KB` | Instant manifest (paths, SHAs, active scratchpad, CLI commands) |
| **L0 Core** | `10_core/core_compact.json` · [[core_rules]] | `{round(ai_idx['sizes_bytes']['core_compact'] / 1024, 1)} KB` | Immutable invariants (`decay = 0.0`, never overridden by archive) |
| **L1 Scratchpad** | `20_active/scratchpad.json` | `{ai_idx['counts']['active_scratchpad_tasks']}` active | Ephemeral task KV notes; auto-harvests packed rule IDs & prunes on close |
| **L2 Frontier** | [[active_state]] · `20_active/contracts.json` | `{round(ai_idx['sizes_bytes']['active_state'] / 1024, 1)} KB` | Capped `<= {cfg.active_frontier_max_chars}` chars; overflow migrates to [[milestones_archive]] |
| **L3 Playbook** | `30_rules/rules_compact.jsonl` · [[rules_index]] | `{ai_idx['counts']['active_rules']}` active | ACE atomic rules ranked by battle score (`helpful - 2*harmful`) |
| **Cold Archive** | [[milestones_archive]] · [[superseded_rules]] · [[lifecycle_log]] | `{round(ai_idx['sizes_bytes']['cold_milestones'] / 1024, 1)} KB` | RD-Forget: 0 tokens by default; unlocked only via `--mode history` |

---

## 2. Post-Task ACE Evolution Status

- **State**: `{mgr_state}` | **Provider**: `{cfg.llm_provider}` | **Last Model**: `{mgr_model}`
- **Last Task**: `{mgr_task}` | **Outcome**: `{mgr_outcome}` | **Timestamp**: `{mgr_ts}`
- **Last Receipt**: `{mgr_note}` (audit trail: [[lifecycle_log]])
- **Anti-Collapse Discipline**: LLMs emit minimal Delta Ops (`ADD` / `VOTE` / `MERGE` / `RETIRE` / `PROMOTE`) and NEVER rewrite the full Playbook. Deterministic Python Grow-and-Refine handles Jaccard deduplication (`>= {cfg.dedup_jaccard_threshold}`) and auto-retires rules when `harmful >= {cfg.auto_retire_harmful_min}` and `harmful > helpful`.
"""

    # 2. 30_rules/rules_index.md
    global_r = [r for r in active_rules if r.get("scope") == "global"]
    proj_r = [r for r in active_rules if r.get("scope") != "global"]

    def _fmt_rows(items: list[dict[str, Any]]) -> str:
        items_sorted = sorted(items, key=ace_battle_score, reverse=True)
        return "\n".join(
            f"| `{r['id']}` | `{r.get('section', 'strategy')}` | `{','.join(r.get('domains') or ['general'])}` | "
            f"`+{r.get('helpful', 0)}/-{r.get('harmful', 0)}` | {_clean_text(r.get('rule', ''))[:120]} |"
            for r in items_sorted
        )

    pages[f"{cfg.ai_partition}/30_rules/rules_index.md"] = _yaml_block({
        "id": "ai-rules-index",
        "type": "rules-index",
        "audience": "ai",
        "status": "active",
        "lang": lang_tag,
        "cues": ["ace", "playbook", "rules", "jsonl", "helpful", "harmful"],
        "verified_at": today,
        "summary": "Projected ACE Playbook table from rules_compact.jsonl ranked by net battle score",
    }) + f"""# ACE Playbook Rules Index (Projected from `rules_compact.jsonl`)

> Back: [[00_AI_HUB]] | Core: [[core_rules]] | Active Frontier: [[active_state]] | Cold Rules: [[superseded_rules]]  
> Active: **{len(active_rules)}** (`global: {len(global_r)}` / `{cfg.project_scope}: {len(proj_r)}`) | Cold/Merged/Retired: **{len(cold_rules)}**  
> Ranking: descending by ACE Net Battle Score (`helpful - 2*harmful`, then `hits`).

## 1. Cross-Project Global Playbook (`scope: global`, {len(global_r)})

| ID | Section | Domains | H+/X- | Compact Rule |
|---|---|---|---:|---|
{_fmt_rows(global_r) if global_r else '| - | - | - | +0/-0 | _empty_ |'}

## 2. Project-Scoped Playbook (`scope: {cfg.project_scope}`, {len(proj_r)})

| ID | Section | Domains | H+/X- | Compact Rule |
|---|---|---|---:|---|
{_fmt_rows(proj_r) if proj_r else '| - | - | - | +0/-0 | _empty_ |'}
"""

    # 3. 99_cold/superseded_rules.md
    cold_rows = "\n".join(
        f"- **`{r['id']}`** (`{r.get('state')}` | `{r.get('valid_from', '')}` | `+{r.get('helpful', 0)}/-{r.get('harmful', 0)}`): {_clean_text(r.get('rule', ''))}"
        for r in cold_rules
    )
    pages[f"{cfg.ai_partition}/99_cold/superseded_rules.md"] = _yaml_block({
        "id": "ai-cold-superseded",
        "type": "cold-archive",
        "audience": "ai",
        "status": "superseded",
        "lang": lang_tag,
        "cues": ["superseded", "merged", "retired", "rd-forget"],
        "verified_at": today,
        "summary": "Provenance store for merged, superseded, and auto-retired rules (0 tokens by default)",
    }) + f"""# Superseded, Merged & Retired Rules Archive (0-Token Cold Store)

> Back: [[00_AI_HUB]] | Active Playbook: [[rules_index]] | Cold Milestones: [[milestones_archive]]  
> **Policy (RD-Forget)**: Retired or merged rules are never deleted, but masked at 0 tokens unless `--mode history` is requested.

{cold_rows if cold_rows else '_None._'}
"""

    # 4. 99_cold/lifecycle_log.md
    rec_rows = "\n".join(
        f"| `{str(r.get('ts', ''))[:19]}` | `{r.get('action', '')}` | {'OK' if r.get('ok') else 'WARN'} | {_clean_text(r.get('summary', ''))[:110]} |"
        for r in reversed(receipts[-25:])
    )
    pages[f"{cfg.ai_partition}/99_cold/lifecycle_log.md"] = _yaml_block({
        "id": "ai-lifecycle-log",
        "type": "lifecycle-log",
        "audience": "ai",
        "status": "active",
        "lang": lang_tag,
        "cues": ["lifecycle", "post-task", "slim", "ace", "audit"],
        "verified_at": today,
        "summary": "Audit log of post-task ACE memory lifecycle runs",
    }) + f"""# Post-Task Memory Lifecycle Log

> Back: [[00_AI_HUB]] | Active Frontier: [[active_state]] | Playbook: [[rules_index]]

| Timestamp | Action | Status | Summary |
|---|---|---|---|
{rec_rows if rec_rows else '| - | - | - | no runs yet |'}
"""

    return pages


def validate_vault(cfg: MemoryConfig) -> dict[str, Any]:
    """Validate 2-partition structure, wikilinks (0 broken / 0 nested), and AI language purity."""
    p = cfg.paths
    all_md = [
        f
        for f in p.vault_root.rglob("*.md")
        if not f.name.startswith("._") and ".obsidian" not in f.parts and ".ace_memory" not in f.parts
    ]
    all_files = [
        f
        for f in p.vault_root.rglob("*")
        if f.is_file() and not f.name.startswith("._") and ".obsidian" not in f.parts and ".ace_memory" not in f.parts
    ]
    valid_targets = {f.stem for f in all_md} | {f.name for f in all_files}

    broken: list[tuple[str, str]] = []
    nested_bugs: list[str] = []
    ai_hanzi_violations: list[str] = []
    link_count = 0

    for md_path in all_md:
        rel_p = str(md_path.relative_to(p.vault_root))
        txt = md_path.read_text(encoding="utf-8", errors="ignore")
        if cfg.ai_english_only and rel_p.startswith(f"{cfg.ai_partition}/") and has_hanzi(txt):
            ai_hanzi_violations.append(rel_p)
        txt_nc = re.sub(r"```.*?```", "", txt, flags=re.S)
        txt_nc = re.sub(r"<!--.*?-->", "", txt_nc, flags=re.S)
        txt_nc = re.sub(r"`[^`\n]+`", "", txt_nc)
        if "[[[" in txt_nc or "]]]" in txt_nc:
            nested_bugs.append(rel_p)
        for m in re.finditer(r"!?\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]", txt_nc):
            target = m.group(1).strip()
            link_count += 1
            if target and target not in valid_targets:
                broken.append((rel_p, target))

    stem_counts = Counter(f.stem for f in all_md)
    dup_stems = [s for s, c in stem_counts.items() if c > 1]
    top_dirs = sorted(d.name for d in p.vault_root.iterdir() if d.is_dir() and not d.name.startswith("."))
    expected_top = sorted([cfg.human_partition, cfg.ai_partition])

    ok = (
        not broken
        and not nested_bugs
        and not dup_stems
        and not ai_hanzi_violations
        and top_dirs == expected_top
    )
    return {
        "ok": ok,
        "top_level_folders": top_dirs,
        "total_md_files": len(all_md),
        "total_wikilinks": link_count,
        "broken_wikilinks": broken,
        "nested_wikilink_bugs": nested_bugs,
        "duplicate_basenames": dup_stems,
        "ai_hanzi_violations": ai_hanzi_violations,
    }


def sync_obsidian_vault(
    cfg: MemoryConfig,
    *,
    dry_run: bool = False,
    force: bool = False,
    enrich_human: bool = True,
) -> dict[str, Any]:
    """Sync AI-managed Obsidian pages, enrich human prose wikilinks, and validate."""
    p = cfg.paths
    if not p.vault_root.is_dir():
        return {"ok": False, "error": f"Vault missing: {p.vault_root} (run `ace-mem init` first)"}

    prev_manifest: dict[str, str] = {}
    if p.sync_manifest.is_file():
        try:
            prev_manifest = json.loads(p.sync_manifest.read_text(encoding="utf-8")).get("rendered_sha", {})
        except Exception:
            pass
    new_manifest = dict(prev_manifest)

    pages = _render_ai_managed_pages(cfg)
    written: list[str] = []
    skipped_unchanged: list[str] = []
    conflicts: list[str] = []

    for rel, content in sorted(pages.items()):
        dst = p.vault_root / rel
        digest = _sha256_text(content)
        if dst.is_file():
            cur_digest = _sha256_text(dst.read_text(encoding="utf-8", errors="replace"))
            if cur_digest == digest:
                skipped_unchanged.append(rel)
                new_manifest[rel] = digest
                continue
            if (rel in prev_manifest) and (cur_digest != prev_manifest[rel]) and (not force):
                conflicts.append(rel)
                continue
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(content, encoding="utf-8")
        new_manifest[rel] = digest
        written.append(rel)

    # Optionally enrich in-body wikilinks inside human partition (only against existing target stems!)
    enriched_human: list[str] = []
    if enrich_human and cfg.inline_concept_links and p.human_dir.is_dir():
        existing_stems = {
            f.stem
            for f in p.vault_root.rglob("*.md")
            if not f.name.startswith("._") and ".obsidian" not in f.parts and ".ace_memory" not in f.parts
        }
        valid_pairs = [
            (phrase, target)
            for phrase, target in cfg.inline_concept_links
            if target.split("#", 1)[0] in existing_stems
        ]
        for md_path in sorted(p.human_dir.rglob("*.md")):
            if md_path.name.startswith("._"):
                continue
            orig = md_path.read_text(encoding="utf-8", errors="replace")
            updated = enrich_inline_wikilinks(orig, self_stem=md_path.stem, concept_links=valid_pairs)
            if updated != orig:
                if not dry_run:
                    md_path.write_text(updated, encoding="utf-8")
                enriched_human.append(str(md_path.relative_to(p.vault_root)))

    if not dry_run:
        graph_path = p.vault_root / ".obsidian" / "graph.json"
        graph_path.parent.mkdir(parents=True, exist_ok=True)
        graph_path.write_text(json.dumps(build_graph_config(cfg), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        p.meta_dir.mkdir(parents=True, exist_ok=True)
        p.sync_manifest.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "updated_at": now_iso(),
                    "layout": "2-partition",
                    "rendered_sha": new_manifest,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    validation = validate_vault(cfg)
    return {
        "ok": bool(validation["ok"] and not conflicts),
        "dry_run": dry_run,
        "written": len(written),
        "skipped_unchanged": len(skipped_unchanged),
        "enriched_human_pages": enriched_human,
        "conflicts": conflicts,
        **validation,
    }
