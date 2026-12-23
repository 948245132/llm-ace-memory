# CLAUDE.md — Claude Code Entrypoint

This repository follows the cross-agent `AGENTS.md` standard.

1. Read [`AGENTS.md`](./AGENTS.md) for the repository's two-zone map (AI Zone vs. Human Zone) and architecture invariants.
2. Read [`AI_BOOTSTRAP.md`](./AI_BOOTSTRAP.md) for the exact step-by-step runbook to deploy and integrate `llm-ace-memory` into a user's project.
3. Read [`llms.txt`](./llms.txt) for the compact file & CLI command reference.

Quick commands (zero pip dependencies, Python 3.9+ stdlib only):
```bash
PYTHONPATH=src python3 -m ace_memory --vault ./vault init --lang en   # or --lang zh
PYTHONPATH=src python3 -m ace_memory --vault ./vault pack --domain backend --task T-01
PYTHONPATH=src python3 -m ace_memory --vault ./vault post-task --task "summary" --outcome pass --close-task T-01 --no-llm
python3 -m unittest discover -s tests -v
```
