"""Source-checkout entry point and backwards-compatible scan import."""

from preflight_repo import scan
from preflight_repo.cli import main

__all__ = ["main", "scan"]

if __name__ == "__main__":
    raise SystemExit(main())
