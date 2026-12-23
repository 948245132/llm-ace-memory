"""Configuration and path resolution for llm-ace-memory (zero dependencies)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_DOMAINS: dict[str, list[str]] = {
    "backend": ["api", "database", "sql", "server", "auth", "queue"],
    "frontend": ["ui", "css", "react", "render", "browser", "component"],
    "infra": ["docker", "ci", "deploy", "k8s", "env", "build"],
    "testing": ["test", "pytest", "assert", "mock", "regression", "benchmark"],
    "data": ["schema", "pipeline", "etl", "json", "csv", "parquet"],
}

DEFAULT_INLINE_LINKS: list[tuple[str, str]] = [
    ("Design Overview", "design_template"),
    ("Tools Hub", "tools_hub"),
    ("Active Frontier", "active_state"),
    ("Core Rules", "core_rules"),
    ("Playbook Index", "rules_index"),
    ("Cold Archive", "milestones_archive"),
]


@dataclass
class VaultPaths:
    """Canonical 2-partition Obsidian vault + runtime metadata paths."""

    vault_root: Path
    human_dir: Path
    ai_dir: Path
    meta_dir: Path

    @property
    def ai_index(self) -> Path:
        return self.ai_dir / "00_AI_INDEX.json"

    @property
    def ai_hub(self) -> Path:
        return self.ai_dir / "00_AI_HUB.md"

    @property
    def core_rules(self) -> Path:
        return self.ai_dir / "10_core" / "core_rules.md"

    @property
    def core_compact(self) -> Path:
        return self.ai_dir / "10_core" / "core_compact.json"

    @property
    def active_state(self) -> Path:
        return self.ai_dir / "20_active" / "active_state.md"

    @property
    def scratchpad(self) -> Path:
        return self.ai_dir / "20_active" / "scratchpad.json"

    @property
    def contracts(self) -> Path:
        return self.ai_dir / "20_active" / "contracts.json"

    @property
    def rules_jsonl(self) -> Path:
        return self.ai_dir / "30_rules" / "rules_compact.jsonl"

    @property
    def rules_index(self) -> Path:
        return self.ai_dir / "30_rules" / "rules_index.md"

    @property
    def cold_milestones(self) -> Path:
        return self.ai_dir / "99_cold" / "milestones_archive.md"

    @property
    def cold_superseded(self) -> Path:
        return self.ai_dir / "99_cold" / "superseded_rules.md"

    @property
    def lifecycle_log(self) -> Path:
        return self.ai_dir / "99_cold" / "lifecycle_log.md"

    @property
    def backups_dir(self) -> Path:
        return self.meta_dir / "backups"

    @property
    def receipts_jsonl(self) -> Path:
        return self.meta_dir / "lifecycle_runs.jsonl"

    @property
    def status_json(self) -> Path:
        return self.meta_dir / "manager_status.json"

    @property
    def sync_manifest(self) -> Path:
        return self.meta_dir / "obsidian_sync_manifest.json"


@dataclass
class MemoryConfig:
    """Complete runtime configuration with sensible project-agnostic defaults."""

    project_name: str = "My Project"
    project_scope: str = "project:default"
    vault_root: Path = field(default_factory=lambda: Path("./vault"))
    human_partition: str = "01_Human_Gallery"
    ai_partition: str = "02_AI_MEMORY"
    human_language: str = "en"
    ai_english_only: bool = True

    # Budgets & retention caps (Anti-Append-Only)
    default_pack_chars: int = 16000
    active_frontier_max_chars: int = 4500
    scratchpad_stale_hours: float = 72.0
    max_rolling_backups: int = 20

    # ACE Grow-and-Refine parameters
    dedup_jaccard_threshold: float = 0.45
    merge_min_jaccard: float = 0.08
    auto_retire_harmful_min: int = 3
    valid_sections: tuple[str, ...] = ("strategy", "pitfall", "contract", "verify")
    domains: dict[str, list[str]] = field(default_factory=lambda: {k: list(v) for k, v in DEFAULT_DOMAINS.items()})
    project_guard_terms: list[str] = field(default_factory=list)

    # LLM backend (Ollama or any OpenAI-compatible API)
    llm_provider: str = "ollama"
    llm_base_url: str = "http://127.0.0.1:11434"
    llm_api_key: str = ""
    fast_model: str = "qwen3:8b"
    reflector_model: str = "qwen3:8b"
    num_ctx: int = 16384
    num_predict: int = 900
    temperature: float = 0.1
    repeat_penalty: float = 1.15
    disable_thinking: bool = True
    unload_after_post_task: bool = True
    timeout_seconds: int = 120

    # Obsidian in-body wikilink enrichment
    inline_concept_links: list[tuple[str, str]] = field(default_factory=lambda: list(DEFAULT_INLINE_LINKS))

    @property
    def paths(self) -> VaultPaths:
        root = self.vault_root.expanduser().resolve()
        return VaultPaths(
            vault_root=root,
            human_dir=root / self.human_partition,
            ai_dir=root / self.ai_partition,
            meta_dir=root / ".ace_memory",
        )


def _load_dotenv_file(dotenv_path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not dotenv_path.is_file():
        return out
    for raw_line in dotenv_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            out[key] = val
    return out


def _as_bool(val: Any, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
    return default


def load_config(
    config_path: str | Path | None = None,
    vault_override: str | Path | None = None,
) -> MemoryConfig:
    """Load config in priority order: CLI override > env vars > JSON config > defaults."""
    cfg = MemoryConfig()
    cwd = Path.cwd()
    dotenv = _load_dotenv_file(cwd / ".env")

    def env_get(name: str) -> str | None:
        if name in os.environ and os.environ[name] != "":
            return os.environ[name]
        if name in dotenv and dotenv[name] != "":
            return dotenv[name]
        return None

    # 1. JSON config file (explicit path or ./ace_memory.config.json)
    json_file: Path | None = None
    if config_path:
        json_file = Path(config_path).expanduser()
    elif (cwd / "ace_memory.config.json").is_file():
        json_file = cwd / "ace_memory.config.json"

    api_key_env_name = "ACE_LLM_API_KEY"
    if json_file and json_file.is_file():
        raw = json.loads(json_file.read_text(encoding="utf-8"))
        cfg.project_name = str(raw.get("project_name", cfg.project_name))
        cfg.project_scope = str(raw.get("project_scope", cfg.project_scope))
        if raw.get("vault_root"):
            vr = Path(str(raw["vault_root"])).expanduser()
            cfg.vault_root = vr if vr.is_absolute() else (json_file.parent / vr)
        cfg.human_partition = str(raw.get("human_partition", cfg.human_partition))
        cfg.ai_partition = str(raw.get("ai_partition", cfg.ai_partition))
        hl = str(raw.get("human_language", cfg.human_language)).strip().lower()
        if hl in ("en", "zh"):
            cfg.human_language = hl
        cfg.ai_english_only = _as_bool(raw.get("ai_english_only"), cfg.ai_english_only)

        budgets = raw.get("budgets") or {}
        cfg.default_pack_chars = int(budgets.get("default_pack_chars", cfg.default_pack_chars))
        cfg.active_frontier_max_chars = int(budgets.get("active_frontier_max_chars", cfg.active_frontier_max_chars))
        cfg.scratchpad_stale_hours = float(budgets.get("scratchpad_stale_hours", cfg.scratchpad_stale_hours))
        cfg.max_rolling_backups = int(budgets.get("max_rolling_backups", cfg.max_rolling_backups))

        ace = raw.get("ace") or {}
        cfg.dedup_jaccard_threshold = float(ace.get("dedup_jaccard_threshold", cfg.dedup_jaccard_threshold))
        cfg.merge_min_jaccard = float(ace.get("merge_min_jaccard", cfg.merge_min_jaccard))
        cfg.auto_retire_harmful_min = int(ace.get("auto_retire_harmful_min", cfg.auto_retire_harmful_min))
        if isinstance(ace.get("valid_sections"), list) and ace["valid_sections"]:
            cfg.valid_sections = tuple(str(x).strip().lower() for x in ace["valid_sections"] if str(x).strip())
        if isinstance(ace.get("domains"), dict):
            cfg.domains = {str(k).lower(): [str(t).lower() for t in v] for k, v in ace["domains"].items() if isinstance(v, list)}
        if isinstance(ace.get("project_guard_terms"), list):
            cfg.project_guard_terms = [str(t).lower() for t in ace["project_guard_terms"] if str(t).strip()]

        llm = raw.get("llm") or {}
        cfg.llm_provider = str(llm.get("provider", cfg.llm_provider)).lower()
        cfg.llm_base_url = str(llm.get("base_url", cfg.llm_base_url)).rstrip("/")
        api_key_env_name = str(llm.get("api_key_env", api_key_env_name))
        cfg.fast_model = str(llm.get("fast_model", cfg.fast_model))
        cfg.reflector_model = str(llm.get("reflector_model", cfg.reflector_model))
        cfg.num_ctx = int(llm.get("num_ctx", cfg.num_ctx))
        cfg.num_predict = int(llm.get("num_predict", cfg.num_predict))
        cfg.temperature = float(llm.get("temperature", cfg.temperature))
        cfg.repeat_penalty = float(llm.get("repeat_penalty", cfg.repeat_penalty))
        cfg.disable_thinking = _as_bool(llm.get("disable_thinking"), cfg.disable_thinking)
        cfg.unload_after_post_task = _as_bool(llm.get("unload_after_post_task"), cfg.unload_after_post_task)
        cfg.timeout_seconds = int(llm.get("timeout_seconds", cfg.timeout_seconds))

        obs = raw.get("obsidian") or {}
        if isinstance(obs.get("inline_concept_links"), list):
            pairs: list[tuple[str, str]] = []
            for item in obs["inline_concept_links"]:
                if isinstance(item, (list, tuple)) and len(item) == 2:
                    pairs.append((str(item[0]), str(item[1])))
            cfg.inline_concept_links = pairs

    # 2. Environment variable overrides
    if env_get("ACE_VAULT_ROOT"):
        cfg.vault_root = Path(env_get("ACE_VAULT_ROOT") or "./vault").expanduser()
    if env_get("ACE_PROJECT_SCOPE"):
        cfg.project_scope = env_get("ACE_PROJECT_SCOPE") or cfg.project_scope
    if env_get("ACE_LLM_PROVIDER"):
        cfg.llm_provider = (env_get("ACE_LLM_PROVIDER") or cfg.llm_provider).lower()
    if env_get("ACE_LLM_BASE_URL"):
        cfg.llm_base_url = (env_get("ACE_LLM_BASE_URL") or cfg.llm_base_url).rstrip("/")
    if env_get(api_key_env_name):
        cfg.llm_api_key = env_get(api_key_env_name) or ""
    if env_get("ACE_FAST_MODEL"):
        cfg.fast_model = env_get("ACE_FAST_MODEL") or cfg.fast_model
    if env_get("ACE_REFLECTOR_MODEL"):
        cfg.reflector_model = env_get("ACE_REFLECTOR_MODEL") or cfg.reflector_model
    if env_get("ACE_UNLOAD_OLLAMA") is not None:
        cfg.unload_after_post_task = _as_bool(env_get("ACE_UNLOAD_OLLAMA"), cfg.unload_after_post_task)
    if env_get("ACE_HUMAN_LANG"):
        hl_env = (env_get("ACE_HUMAN_LANG") or "en").strip().lower()
        if hl_env in ("en", "zh"):
            cfg.human_language = hl_env
    if env_get("ACE_AI_ENGLISH_ONLY") is not None:
        cfg.ai_english_only = _as_bool(env_get("ACE_AI_ENGLISH_ONLY"), cfg.ai_english_only)

    # 3. Direct CLI override
    if vault_override:
        cfg.vault_root = Path(vault_override).expanduser()

    return cfg
