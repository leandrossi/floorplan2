from __future__ import annotations

import argparse
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
API_ROOT = ROOT / "apps" / "api"
sys.path.insert(0, str(API_ROOT))

from app.db.seeds.catalog import seed_catalog  # noqa: E402
from app.db.session import get_session_factory  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed demo catalog products and prices.")
    parser.add_argument("--currency", default="EUR", help="Currency for seeded prices.")
    args = parser.parse_args()

    session_factory = get_session_factory()
    db = session_factory()
    try:
        seed_catalog(db, currency=args.currency.upper())
        db.commit()
    finally:
        db.close()

    print(f"Seeded catalog prices in {args.currency.upper()}.")


if __name__ == "__main__":
    main()
