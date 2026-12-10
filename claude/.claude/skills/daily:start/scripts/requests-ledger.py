#!/usr/bin/env python3
"""
남이 나에게 한 요청(Slack 멘션, #tech_devops_request)을 날짜를 넘겨 보관하는 원장.

Slack에는 "처리하지 않은 요청"이라는 상태가 없어서, 한 번 본 요청을 닫을 때까지 여기에 둔다.
키는 "<channel_id>:<message_ts>"(요청 메시지 하나)라 같은 요청이 두 번 쌓이지 않는다.

사용법:
  python3 requests-ledger.py list
      열린 요청 전부와 닫힌 요청의 키 목록을 출력한다
  python3 requests-ledger.py upsert --file <json> [--today YYYY-MM-DD] [--dry-run]
      <json>은 요청 배열. 키가 같으면 받은 필드만 덮어쓰고 first_seen은 지킨다

요청 필드:
  key, channel_id, message_ts, permalink, channel, from, asked_at(KST "YYYY-MM-DD HH:MM"),
  source(mention | request_channel | group_mention), summary, state, state_reason,
  work_ref(세션·PR 근거 | null), registered_ref(Jira 키·Task·TickTick | null)

state:
  열림  unanswered(답 없음) | answered_only(답했으나 작업·등록 없음) | registered(등록됨, 작업 없음)
        | in_progress(작업 중) | unowned(요청 채널·그룹 멘션, 담당자 없음)
  닫힘  done | others(다른 사람이 담당) | not_request(요청 아님) | dismissed(사용자가 안 하기로 함)
"""

import argparse
import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

LEDGER_PATH = Path.home() / ".claude" / "todo-sync" / "requests.json"

OPEN_STATES = {"unanswered", "answered_only", "registered", "in_progress", "unowned"}
CLOSED_STATES = {"done", "others", "not_request", "dismissed"}
REQUIRED_FIELDS = ("key", "state")


def load() -> dict:
    if not LEDGER_PATH.exists():
        return {"requests": {}}
    return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))


def save(ledger: dict) -> None:
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=LEDGER_PATH.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, LEDGER_PATH)


def open_days(entry: dict, today: date) -> int:
    """요청이 올라온 날부터 오늘까지 지난 날 수. asked_at이 없으면 first_seen으로 센다"""
    origin = (entry.get("asked_at") or entry.get("first_seen") or "")[:10]
    try:
        return (today - date.fromisoformat(origin)).days
    except ValueError:
        return 0


def cmd_list(args: argparse.Namespace) -> dict:
    today = date.fromisoformat(args.today)
    entries = load()["requests"]
    opened = [
        {**entry, "open_days": open_days(entry, today)}
        for entry in entries.values()
        if entry["state"] in OPEN_STATES
    ]
    opened.sort(key=lambda entry: entry["open_days"], reverse=True)
    closed = sorted(key for key, entry in entries.items() if entry["state"] in CLOSED_STATES)
    return {"success": True, "open": opened, "closed_keys": closed}


def cmd_upsert(args: argparse.Namespace) -> dict:
    incoming = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if not isinstance(incoming, list):
        return {"success": False, "error": "--file must hold a JSON array of requests"}

    ledger = load()
    entries = ledger["requests"]
    added, changed, unchanged = [], [], []

    for request in incoming:
        missing = [field for field in REQUIRED_FIELDS if not request.get(field)]
        if missing:
            return {"success": False, "error": f"missing {missing} in {request}"}
        state = request["state"]
        if state not in OPEN_STATES | CLOSED_STATES:
            return {"success": False, "error": f"unknown state '{state}' for {request['key']}"}

        key = request["key"]
        previous = entries.get(key)
        if previous is None:
            entries[key] = {**request, "first_seen": args.today, "updated": args.today}
            added.append(key)
            continue

        merged = {**previous, **request, "first_seen": previous["first_seen"]}
        if {k: v for k, v in merged.items() if k != "updated"} == {
            k: v for k, v in previous.items() if k != "updated"
        }:
            unchanged.append(key)
            continue
        merged["updated"] = args.today
        if previous["state"] != state:
            merged["previous_state"] = previous["state"]
        entries[key] = merged
        changed.append(key)

    if not args.dry_run:
        save(ledger)
    return {
        "success": True, "dry_run": args.dry_run, "path": str(LEDGER_PATH),
        "added": added, "changed": changed, "unchanged": len(unchanged),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    list_parser = sub.add_parser("list")
    list_parser.add_argument("--today", default=date.today().isoformat())
    list_parser.set_defaults(run=cmd_list)

    upsert_parser = sub.add_parser("upsert")
    upsert_parser.add_argument("--file", required=True)
    upsert_parser.add_argument("--today", default=date.today().isoformat())
    upsert_parser.add_argument("--dry-run", action="store_true")
    upsert_parser.set_defaults(run=cmd_upsert)

    args = parser.parse_args()
    result = args.run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
