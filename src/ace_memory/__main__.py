"""Allow running via `python3 -m ace_memory`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
