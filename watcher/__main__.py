"""Command-line entrypoint.

Exit codes: 0 = ran cleanly, 1 = misconfigured or delivery failed. Anything
that would produce a silent no-op or a malformed message exits non-zero
instead, so a broken schedule is visible rather than quietly dead.
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from .config import ConfigError, load_config
from .notify import NotifierError, build_notifier
from .run import run
from .tmdb import TMDBAuthError, TMDBClient, TMDBError

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path):
    """Populate os.environ from a .env file for local runs (no dependency).

    Existing environment variables win, so CI secrets are never overridden.
    """
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def read_state(path):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # A corrupt state file would otherwise wedge every future run; the
        # cost of resetting is one duplicate notification.
        logging.warning("%s is unreadable; starting from an empty state", path.name)
        return {}


class _DryRunNotifier:
    def describe(self):
        return "dry-run"

    def send(self, report):
        print("--- would send " + "-" * 40)
        print(f"Subject: {report.subject}\n")
        print(report.body)
        print("-" * 55)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="watcher", description=__doc__)
    parser.add_argument("--config", default=ROOT / "config.json", type=Path)
    parser.add_argument("--state", default=ROOT / "state.json", type=Path)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the message instead of sending it, and leave state untouched",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    load_dotenv(ROOT / ".env")

    try:
        config = load_config(args.config)
        client = TMDBClient(os.environ.get("TMDB_API_KEY", ""))
        notifier = _DryRunNotifier() if args.dry_run else build_notifier(os.environ)
    except (ConfigError, TMDBAuthError, NotifierError) as exc:
        logging.error("%s", exc)
        return 1

    logging.info(
        "Checking %d title(s) in %s via %s",
        len(config["movies"]),
        config["region"],
        notifier.describe(),
    )

    try:
        new_state = run(config, read_state(args.state), client, notifier)
    except (TMDBError, NotifierError) as exc:
        logging.error("%s", exc)
        return 1

    if args.dry_run:
        logging.info("Dry run: state not written")
        return 0

    args.state.write_text(
        json.dumps(new_state, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    logging.info("State saved to %s", args.state.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
