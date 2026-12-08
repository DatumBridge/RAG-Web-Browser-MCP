#!/usr/bin/env python3
"""Keep hand-written registry_docs. The parent generator must not replace them."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "registry_docs"
EXPECTED = ("check_apify_status.md", "search_web.md", "fetch_page.md")

missing = [name for name in EXPECTED if not (ROOT / name).is_file()]
if missing:
    raise SystemExit(f"missing registry docs: {', '.join(missing)}")
print(len(EXPECTED))
