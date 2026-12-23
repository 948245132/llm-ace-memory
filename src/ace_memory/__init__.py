"""
llm-ace-memory
==============
Project-agnostic 4-layer LLM Context & ACE (Agentic Context Engineering)
Memory Management Framework with a 2-partition Obsidian Vault.
"""

from .config import MemoryConfig, VaultPaths, load_config
from .hub import (
    ace_battle_score,
    compile_compact_store,
    init_vault,
    load_compact_rules,
    pack_context,
    save_compact_rules,
    search_memory,
    vote_rule,
)
from .ace_engine import apply_ace_deltas, cleanup_hygiene, run_post_task, slim_memory
from .vault_sync import enrich_inline_wikilinks, sync_obsidian_vault, validate_vault

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "MemoryConfig",
    "VaultPaths",
    "load_config",
    "init_vault",
    "compile_compact_store",
    "load_compact_rules",
    "save_compact_rules",
    "ace_battle_score",
    "pack_context",
    "search_memory",
    "vote_rule",
    "apply_ace_deltas",
    "slim_memory",
    "cleanup_hygiene",
    "run_post_task",
    "enrich_inline_wikilinks",
    "sync_obsidian_vault",
    "validate_vault",
]
