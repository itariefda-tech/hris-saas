"""Standalone maintenance command; never imports/bootstrap-mutates the app."""
import argparse
import importlib.util
import json
import sqlite3
from pathlib import Path

# Do not execute services/__init__.py: it imports application dependencies that
# need not exist in the host's maintenance Python environment.
module_path = Path(__file__).resolve().parents[1] / "services" / "employee_capability_storage.py"
spec = importlib.util.spec_from_file_location("employee_capability_storage", module_path)
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "apply", "prepare-drop"))
    parser.add_argument("--database", required=True, help="Explicit SQLite target; no environment fallback")
    parser.add_argument("--backup-path")
    parser.add_argument("--expected-checksum")
    parser.add_argument("--confirm-maintenance", action="store_true", help="Confirm all application/background writers are stopped")
    args = parser.parse_args()
    if args.action in {"apply", "prepare-drop"} and not args.backup_path:
        parser.error("--backup-path is required")
    if args.action == "apply" and (not args.expected_checksum or not args.confirm_maintenance):
        parser.error("apply requires --expected-checksum and --confirm-maintenance")
    try:
        if args.action == "preflight":
            result = storage.preflight(args.database)
        elif args.action == "apply":
            result = storage.apply(args.database, backup_path=args.backup_path, expected_checksum=args.expected_checksum)
        else:
            result = storage.prepare_drop(args.database, backup_path=args.backup_path)
        print(json.dumps(result, indent=2))
        return 0 if result.get("ready", True) else 1
    except (ValueError, RuntimeError, OSError, sqlite3.Error) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
