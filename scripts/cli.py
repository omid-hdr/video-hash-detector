"""CLI helpers for local smoke tests without the UI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.core.config import ensure_data_dirs
from app.services.blacklist_service import BlacklistService
from app.services.detect_service import DetectService
from app.storage.database import init_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Video Hash Detector CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_add = sub.add_parser("blacklist-add", help="Add a video to blacklist")
    p_add.add_argument("path")
    p_add.add_argument("--label", default="")
    p_add.add_argument("--notes", default="")

    sub.add_parser("blacklist-list", help="List blacklist entries")

    p_det = sub.add_parser("detect", help="Hash + compare a probe video")
    p_det.add_argument("path")

    args = parser.parse_args()
    ensure_data_dirs()
    init_db()

    if args.cmd == "blacklist-add":
        svc = BlacklistService()
        out = svc.add_from_path(args.path, label=args.label, notes=args.notes or None)
        print(json.dumps({"id": out["id"], "sha256": out["exact_sha256"], "frames": out["sampled_frame_count"]}, ensure_ascii=False, indent=2))
    elif args.cmd == "blacklist-list":
        svc = BlacklistService()
        print(json.dumps(svc.list_items(), ensure_ascii=False, indent=2))
    elif args.cmd == "detect":
        svc = DetectService()
        out = svc.detect_path(Path(args.path))
        slim = {
            "decision": out["decision"],
            "reason": out["decision_reason"],
            "best_match": out["best_match"],
            "matches": out["matches"],
            "probe_sha256": out["probe"]["exact_sha256"],
        }
        print(json.dumps(slim, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
