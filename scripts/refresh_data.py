"""Optional catalog refresh script: fetch ~1,600 English Master's programs from DAAD public API
and rebuild `data/destudy.db` (never touches personal `data/user_workspace.db`).

Usage:
    python scripts/refresh_data.py --rebuild
    uv run --extra pipeline python scripts/refresh_data.py --daad --rebuild
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from destudy_mcp.db import DAAD_JSON_PATH, DATA_DIR, DB_PATH, build_db, db_stats  # noqa: E402

USER_AGENT = "DeStudyMCPBot/0.3 (personal study project)"
DAAD_API = "https://www2.daad.de/deutschland/studienangebote/international-programmes/api/solr/en/search.json"


def fetch_daad(max_items: int = 2000, page_size: int = 100, delay: float = 0.35) -> int:
    import httpx

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    courses: list[dict] = []
    offset = 0
    total = None
    with httpx.Client(headers=headers, timeout=20, follow_redirects=True) as client:
        while offset < max_items and (total is None or offset < total):
            params = [
                ("degree[]", "2"),  # Master's
                ("lang[]", "2"),    # English
                ("limit", str(page_size)),
                ("offset", str(offset)),
                ("display", "list"),
            ]
            r = client.get(DAAD_API, params=params)
            r.raise_for_status()
            data = r.json()
            if total is None:
                total = int(data.get("numResults", 0))
                print(f"DAAD API reports {total} English-taught Master's programs")
            batch = data.get("courses", [])
            if not batch:
                break
            courses.extend(batch)
            offset += len(batch)
            print(f"  fetched {len(courses)}/{min(total, max_items)}")
            time.sleep(delay)

    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "DAAD International Programmes",
        "count": len(courses),
        "courses": courses,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DAAD_JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(courses)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daad", action="store_true", help="Fetch DAAD English Master's catalog")
    ap.add_argument("--daad-max", type=int, default=2000)
    ap.add_argument("--rebuild", action="store_true", help="Rebuild data/destudy.db")
    args = ap.parse_args()

    if args.daad:
        n = fetch_daad(max_items=args.daad_max)
        print(f"Saved {n} DAAD courses -> {DAAD_JSON_PATH}")

    if args.rebuild or args.daad:
        counts = build_db(DB_PATH)
        print("Rebuilt destudy.db:", counts)
        print("Stats:", json.dumps(db_stats(DB_PATH), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
