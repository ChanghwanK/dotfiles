#!/usr/bin/env python3
"""
Handoff(작업 인계) 저장/로드/렌더/소비 스크립트.

자리 비움과 다른 세션 인계를 같은 저장소로 다룬다. 작업(task)마다 목표, 결정, 산출물,
열린 질문, 함정, 재개 프롬프트를 담고, 저장 때 작업별 Markdown 인계 문서를 만든다.

사용법:
  python3 handoff.py save --reason REASON --data PATH [--mode pause|handoff]
  python3 handoff.py load [--task ID]
  python3 handoff.py render [--task ID]
  python3 handoff.py consume [--task ID]

출력: JSON (render는 Markdown)
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

TMP_DIR = Path.home() / ".claude" / "tmp"
LATEST = TMP_DIR / "handoff-latest.json"
LATEST_MD = TMP_DIR / "handoff-latest.md"
# 작업별 인계 문서. 새 세션이 Read로 바로 읽는 정본이며 tmp와 달리 정리 대상이 아니다.
DOC_DIR = Path.home() / ".claude" / "handoffs"

# 아카이브 보관 기간. 초과분은 save 시 자동 삭제된다.
ARCHIVE_RETENTION_DAYS = 14
SCHEMA_VERSION = 2

TASK_LIST_FIELDS = (
    "decisions", "findings", "artifacts", "files", "refs",
    "open_questions", "next", "pitfalls", "history",
)


def _out(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _slug(text: str) -> str:
    s = re.sub(r"[^0-9A-Za-z가-힣]+", "-", text).strip("-").lower()
    return (s[:48] or "task").strip("-")


def _git(args, cwd):
    try:
        r = subprocess.run(
            ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=5
        )
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _source_auto(cwd: str) -> dict:
    """현재 디렉터리의 git 상태를 자동으로 채운다. git 레포가 아니면 cwd만 남긴다."""
    src = {"cwd": cwd}
    top = _git(["rev-parse", "--show-toplevel"], cwd)
    if not top:
        return src
    src["repo_root"] = top
    src["branch"] = _git(["rev-parse", "--abbrev-ref", "HEAD"], cwd)
    src["head"] = _git(["log", "-1", "--format=%h %s"], cwd)
    status = _git(["status", "--short"], cwd) or ""
    lines = [ln for ln in status.splitlines() if ln.strip()]
    src["dirty_files"] = lines[:30]
    src["dirty_count"] = len(lines)
    return src


def _normalize_task(t: dict, idx: int) -> dict:
    task = dict(t)
    title = task.get("title") or task.get("task") or f"task-{idx + 1}"
    task["title"] = title
    task.pop("task", None)
    task["id"] = task.get("id") or _slug(title)
    task.setdefault("status", "in_progress")
    task.setdefault("goal", "")
    task.setdefault("context", "")
    task.setdefault("resume_prompt", "")
    for f in TASK_LIST_FIELDS:
        task.setdefault(f, [])
    return task


def _upgrade(handoff: dict) -> dict:
    """v1(in_progress/next/notes)을 v2(tasks)로 변환한다. 읽기 시점 변환이라 파일은 그대로다."""
    if handoff.get("version", 1) >= 2:
        handoff["tasks"] = [
            _normalize_task(t, i) for i, t in enumerate(handoff.get("tasks", []))
        ]
        return handoff
    tasks = [
        _normalize_task({"title": t.get("task", ""), "context": t.get("context", "")}, i)
        for i, t in enumerate(handoff.get("in_progress", []))
    ]
    return {
        "version": SCHEMA_VERSION,
        "timestamp": handoff.get("timestamp"),
        "reason": handoff.get("reason", ""),
        "mode": "pause",
        "status": handoff.get("status", "pending"),
        "source": {},
        "tasks": tasks,
        "completed": handoff.get("completed", []),
        "next": handoff.get("next", []),
        "notes": handoff.get("notes", ""),
        "upgraded_from": 1,
    }


def _bullets(items, fmt=None) -> list:
    out = []
    for it in items:
        if isinstance(it, dict):
            out.append(f"- {fmt(it) if fmt else json.dumps(it, ensure_ascii=False)}")
        else:
            out.append(f"- {it}")
    return out


def _render_task(task: dict, handoff: dict) -> str:
    src = handoff.get("source", {})
    lines = [
        f"# 인계: {task['title']}",
        "",
        f"- id: `{task['id']}`",
        f"- 상태: {task['status']}",
        f"- 저장: {handoff.get('timestamp', '')} ({handoff.get('mode', '')}, {handoff.get('reason', '')})",
    ]
    if src.get("cwd"):
        lines.append(f"- 작업 위치: `{task.get('cwd') or src['cwd']}`")
    if src.get("branch"):
        lines.append(f"- 브랜치: `{src['branch']}` ({src.get('head', '')}), 미커밋 {src.get('dirty_count', 0)}건")
    if src.get("session_id"):
        lines.append(f"- 원본 세션: `{src['session_id']}`")
    if src.get("transcript"):
        lines.append(f"- 대화 기록: `{src['transcript']}`")

    def section(title, body):
        if body:
            lines.extend(["", f"## {title}", ""])
            lines.extend(body if isinstance(body, list) else [body])

    section("목표", task.get("goal"))
    section("배경", task.get("background"))
    section("현재 상태", task.get("context"))
    section("흐름", _bullets(task["history"]))
    section("결정", _bullets(task["decisions"], lambda d: f"{d.get('decision', '')} (이유: {d.get('why', '')})"))
    section("확인한 사실", _bullets(task["findings"]))
    section("산출물", _bullets(task["artifacts"], lambda a: f"{a.get('title', '')}: `{a.get('path') or a.get('url', '')}`"))
    section("관련 파일", _bullets(task["files"]))
    section("참고", _bullets(task["refs"]))
    section("열린 질문", _bullets(task["open_questions"]))
    section("함정과 주의", _bullets(task["pitfalls"]))
    section("다음 할 것", _bullets(task["next"]))
    if task.get("resume_prompt"):
        lines.extend(["", "## 새 세션 시작 프롬프트", "", "```", task["resume_prompt"], "```"])
    return "\n".join(lines) + "\n"


def _render_all(handoff: dict) -> str:
    parts = [
        f"# Handoff ({handoff.get('timestamp', '')}, {handoff.get('reason', '')})",
        "",
    ]
    for i, t in enumerate(handoff["tasks"], 1):
        parts.append(f"{i}. **{t['title']}** [{t['status']}] `{DOC_DIR / (t['id'] + '.md')}`")
    if handoff.get("completed"):
        parts.extend(["", "## 완료", ""] + _bullets(handoff["completed"]))
    if handoff.get("next"):
        parts.extend(["", "## 다음", ""] + _bullets(handoff["next"]))
    if handoff.get("notes"):
        parts.extend(["", "## 메모", "", handoff["notes"]])
    return "\n".join(parts) + "\n"


def _read_latest():
    if not LATEST.exists():
        return None, "저장된 handoff가 없습니다."
    try:
        return _upgrade(json.loads(LATEST.read_text(encoding="utf-8"))), None
    except json.JSONDecodeError:
        return None, "handoff 파일 파싱 실패"


def _write_docs(handoff: dict) -> list:
    DOC_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for t in handoff["tasks"]:
        p = DOC_DIR / f"{t['id']}.md"
        p.write_text(_render_task(t, handoff), encoding="utf-8")
        paths.append(str(p))
    LATEST_MD.write_text(_render_all(handoff), encoding="utf-8")
    return paths


def _cleanup_old_archives(now: datetime) -> list:
    removed = []
    cutoff = now.timestamp() - ARCHIVE_RETENTION_DAYS * 86400
    for archive in TMP_DIR.glob("handoff-????-??-??-????.json"):
        try:
            if archive.stat().st_mtime < cutoff:
                archive.unlink()
                removed.append(archive.name)
        except OSError:
            continue
    return removed


def save(reason: str, data_path: str, mode: str) -> None:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    payload_path = Path(data_path)
    if not payload_path.exists():
        _out({"ok": False, "error": f"데이터 파일을 찾을 수 없습니다: {data_path}"})
        sys.exit(1)
    try:
        payload = json.loads(payload_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        _out({"ok": False, "error": f"JSON 파싱 실패: {e}"})
        sys.exit(1)

    if "tasks" not in payload and "in_progress" in payload:
        payload = _upgrade({**payload, "version": 1})

    tasks = [_normalize_task(t, i) for i, t in enumerate(payload.get("tasks", []))]
    ids = [t["id"] for t in tasks]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        _out({"ok": False, "error": f"task id 중복: {dup}. 병합하거나 id를 지정하세요."})
        sys.exit(1)

    # 기존 pending은 SKILL.md Step 1에서 payload에 병합했다는 전제로 consumed 처리
    if LATEST.exists():
        try:
            existing = json.loads(LATEST.read_text(encoding="utf-8"))
            if existing.get("status") == "pending":
                existing["status"] = "consumed"
                LATEST.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
        except json.JSONDecodeError:
            pass

    now = datetime.now().astimezone()
    source = _source_auto(os.getcwd())
    source.update(payload.get("source", {}))
    handoff = {
        "version": SCHEMA_VERSION,
        "timestamp": now.isoformat(),
        "reason": reason,
        "mode": mode,
        "status": "pending",
        "source": source,
        "tasks": tasks,
        "completed": payload.get("completed", []),
        "next": payload.get("next", []),
        "notes": payload.get("notes", ""),
    }
    LATEST.write_text(json.dumps(handoff, ensure_ascii=False, indent=2), encoding="utf-8")
    archive_path = TMP_DIR / f"handoff-{now.strftime('%Y-%m-%d-%H%M')}.json"
    shutil.copy2(LATEST, archive_path)
    docs = _write_docs(handoff)
    removed = _cleanup_old_archives(now)

    # stale payload가 다음 pause에서 재사용되는 사고 방지 (2026-07-03 실제 발생)
    try:
        payload_path.unlink()
    except OSError:
        pass

    _out({
        "ok": True,
        "path": str(LATEST),
        "summary_md": str(LATEST_MD),
        "task_docs": docs,
        "archive": str(archive_path),
        "removed_archives": removed,
        "source": source,
        "task_ids": ids,
    })


def _elapsed(ts):
    try:
        minutes = int((datetime.now().astimezone() - datetime.fromisoformat(ts)).total_seconds() // 60)
    except (TypeError, ValueError):
        return "알 수 없음"
    h, m = divmod(minutes, 60)
    return f"{h}시간 {m}분" if h else f"{m}분"


def _find_task(handoff, key):
    for i, t in enumerate(handoff["tasks"], 1):
        if key in (t["id"], str(i)):
            return t
    return None


def load(task_key) -> None:
    handoff, err = _read_latest()
    if err:
        _out({"ok": False, "error": err})
        sys.exit(0)
    if handoff.get("status") != "pending":
        _out({"ok": False, "error": "pending 상태의 handoff가 없습니다."})
        sys.exit(0)
    result = {"ok": True, "elapsed": _elapsed(handoff.get("timestamp"))}
    if task_key:
        t = _find_task(handoff, task_key)
        if not t:
            _out({"ok": False, "error": f"task를 찾을 수 없습니다: {task_key}",
                  "task_ids": [x["id"] for x in handoff["tasks"]]})
            sys.exit(0)
        result.update({"source": handoff.get("source", {}), "task": t,
                       "task_doc": str(DOC_DIR / f"{t['id']}.md")})
    else:
        result["handoff"] = handoff
        result["task_docs"] = {t["id"]: str(DOC_DIR / f"{t['id']}.md") for t in handoff["tasks"]}
    _out(result)


def render(task_key) -> None:
    handoff, err = _read_latest()
    if err:
        print(err)
        sys.exit(0)
    if task_key:
        t = _find_task(handoff, task_key)
        print(_render_task(t, handoff) if t else f"task를 찾을 수 없습니다: {task_key}")
    else:
        print(_render_all(handoff))


def consume(task_key) -> None:
    handoff, err = _read_latest()
    if err:
        _out({"ok": False, "error": err})
        sys.exit(1)
    now = datetime.now().astimezone().isoformat()
    if task_key:
        t = _find_task(handoff, task_key)
        if not t:
            _out({"ok": False, "error": f"task를 찾을 수 없습니다: {task_key}"})
            sys.exit(1)
        handoff["tasks"] = [x for x in handoff["tasks"] if x["id"] != t["id"]]
        handoff.setdefault("completed", []).append(f"{t['title']} (인계 종료 {now[:16]})")
        if not handoff["tasks"]:
            handoff["status"] = "consumed"
            handoff["consumed_at"] = now
    else:
        handoff["status"] = "consumed"
        handoff["consumed_at"] = now
    LATEST.write_text(json.dumps(handoff, ensure_ascii=False, indent=2), encoding="utf-8")
    LATEST_MD.write_text(_render_all(handoff), encoding="utf-8")
    _out({"ok": True, "status": handoff["status"],
          "remaining": [x["id"] for x in handoff["tasks"]]})


def main():
    parser = argparse.ArgumentParser(description="Handoff(작업 인계) 관리")
    sub = parser.add_subparsers(dest="command", required=True)
    sp = sub.add_parser("save")
    sp.add_argument("--reason", required=True)
    sp.add_argument("--data", required=True)
    sp.add_argument("--mode", choices=["pause", "handoff"], default="pause")
    for name in ("load", "render", "consume"):
        p = sub.add_parser(name)
        p.add_argument("--task", default=None, help="task id 또는 1부터 시작하는 번호")
    args = parser.parse_args()
    if args.command == "save":
        save(args.reason, args.data, args.mode)
    elif args.command == "load":
        load(args.task)
    elif args.command == "render":
        render(args.task)
    else:
        consume(args.task)


if __name__ == "__main__":
    main()
