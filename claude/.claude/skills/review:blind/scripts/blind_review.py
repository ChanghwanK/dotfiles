#!/usr/bin/env python3
"""독립 리뷰(review:blind)의 준비·검사·Codex 실행·회차 기록을 맡는다.

  blind_review.py init   <run_dir> --about "<대상 한 줄>" --context <context.md> --files <path> ... [--web]
  blind_review.py check  <run_dir> [--allow <단어> ...]
  blind_review.py codex  <run_dir> [--effort high] [--timeout 900]
  blind_review.py record --target "<대상>" --first-only-major N --second-only-major N [--note "..."]  (2차를 한 회차만)

run_dir 구조:
  context.md         Claude가 채운 사용 맥락 (리뷰어에게 직접 보이지 않음)
  src/               Notion 등에서 받아 둔 원본 (선택)
  review/brief.md    리뷰어가 읽는 brief
  review/target/     대상 파일 사본. 두 리뷰어가 같은 사본을 읽는다
  out/               리뷰 결과와 로그. 리뷰어 작업 디렉터리(review/) 밖에 둔다
  meta.json          웹 조회 허용 여부 등 실행 설정

- init: 사본을 임시 디렉터리에 다 만든 뒤 review/와 교체한다. 입력이 review/ 안에 있으면 거부한다.
  이전 회차의 out/은 out-<시각>/으로 옮겨 새 회차 리뷰어에게 보이지 않게 한다
- check: (1) 작성자 관점으로 보이는 어구, (2) 사용 맥락 항목의 누락·빈 값·자리표시자·"(확인 필요)",
  (3) 사용 맥락 안의 제목 수준 오류를 경고한다. 차단하지 않는다
- codex: codex 바이너리를 직접 실행한다(셸 alias를 거치지 않음). 항상 read-only, ephemeral, 작업 디렉터리는 review/
- record: 회차 요약을 ~/.claude/review-blind/history.tsv에 한 줄 덧붙인다(재검토 기준 판정용)

stdlib only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "assets" / "brief-template.md"
HISTORY = Path.home() / ".claude" / "review-blind" / "history.tsv"
REQUIRED_SECTIONS = ["용도", "사용 흐름", "독자", "환경과 함께 쓰는 문서", "현재 상태", "리뷰 범위"]
WEB_RULES = {
    True: "공개 기술의 사실 주장은 웹에서 공식 문서로 확인해도 된다. 확인한 출처 URL을 근거에 붙인다",
    False: "웹 조회는 하지 않는다",
}

# 단어 하나가 아니라 작성자가 자기 판단·선택·이력을 서술하는 어구를 찾는다.
# 산출물의 주제어(결정, 대안, 요구)가 사용 맥락에 나오는 것만으로는 걸리지 않게 한다
CONTEXT_PATTERNS = [
    (r"요구(사항)?(을|를)? ?(반영|충족|대로)|(사용자|작성자|팀)(가|이) (원한|원하는|바라는|요청한)|요청(한|했|대로|에 따라)", "사용자 요구"),
    (r"결정(했|한|된|함|하였)|(으로|로) 정했|채택(했|한)", "결정 사항"),
    (r"(결정|선택|채택|변경|바꾼) 이유|이유(는|로) |때문에 (바꿨|넣었|뺐|골랐)", "결정 이유"),
    (r"개편|개정판|기존 (템플릿|안|버전|방식)|이전 (버전|리뷰|안|회차)|(지난|앞선) 리뷰|\bv\d+\b", "이전 버전·이전 리뷰"),
    (r"반영(했|한|함)|고쳤|바꿨|수정했", "작성자 변경 이력"),
    (r"버린 안|기각(했|한)|대안으로|검토했지만", "버린 안"),
    (r"다시 제안|제안하지 말", "비판 범위 제한"),
    (r"걱정|우려|확신|(잘|괜찮게) ?(된|됐)|좋아 보|맞는지|문제(가)? 없을 것", "작성자 판단·기대 결론"),
    (r"(?i)\b(requirements?|decided|decision|rationale|we chose|previous review)\b", "작성자 관점(영어)"),
]


def _shallow(root: Path) -> bool:
    return len(root.parts) <= 3  # 예: ('/', 'Users', '<name>') 또는 ('/', 'private', 'tmp')


def cmd_init(a: argparse.Namespace) -> int:
    run = Path(a.run_dir).expanduser().resolve()
    review = run / "review"
    files = [Path(f).expanduser().resolve() for f in a.files]
    ctx_path = Path(a.context).expanduser().resolve()
    missing = [str(f) for f in files + [ctx_path] if not f.is_file()]
    if missing:
        print(json.dumps({"ok": False, "reason": "missing files", "files": missing}, ensure_ascii=False), file=sys.stderr)
        return 1
    bad_headings = [l for l in ctx_path.read_text(encoding="utf-8").splitlines() if re.match(r"^(#|##|#{4,}) ", l)]
    if bad_headings:  # brief 안에서 사용 맥락 경계를 깨뜨려 check가 뒤 항목을 못 보게 된다
        print(json.dumps({"ok": False, "reason": "context.md는 ### 항목 제목만 쓸 수 있다", "lines": bad_headings},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    nested = [str(f) for f in files + [ctx_path] if review in f.parents]
    if nested:
        print(json.dumps({"ok": False, "reason": "input inside review/ (would be deleted on re-init)", "files": nested},
                         ensure_ascii=False), file=sys.stderr)
        return 1

    root = Path(os.path.commonpath([str(f.parent) for f in files]))
    staging = run / "review.tmp"
    if staging.exists():
        shutil.rmtree(staging)
    (staging / "target").mkdir(parents=True)
    copied, used = [], set()
    for f in files:
        if _shallow(root):  # 루트가 서로 다른 파일: 홈 경로가 드러나지 않게 상위 폴더 이름만 쓴다
            rel = Path(f.parent.name) / f.name
            n = 2
            while rel.as_posix() in used:
                rel = Path(f"{f.parent.name}-{n}") / f.name
                n += 1
        else:
            rel = f.relative_to(root)
        used.add(rel.as_posix())
        dst = staging / "target" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
        copied.append(f"target/{rel.as_posix()}")

    brief = TEMPLATE.read_text(encoding="utf-8")
    brief = (brief.replace("{about}", a.about.strip())
                  .replace("{context}", ctx_path.read_text(encoding="utf-8").strip())
                  .replace("{web_rule}", WEB_RULES[a.web])
                  .replace("{files}", "\n".join(f"- {c}" for c in copied)))
    (staging / "brief.md").write_text(brief, encoding="utf-8")

    if review.exists():
        shutil.rmtree(review)
    staging.rename(review)
    out = run / "out"
    archived = None
    if out.exists() and any(out.iterdir()):
        archived = run / f"out-{dt.datetime.now():%Y%m%d-%H%M%S}"
        out.rename(archived)
    out.mkdir(exist_ok=True)
    (run / "meta.json").write_text(json.dumps({"web": a.web}), encoding="utf-8")
    print(json.dumps({"ok": True, "brief": str(review / "brief.md"), "files": copied, "web": a.web,
                      "archived_previous_out": str(archived) if archived else None}, ensure_ascii=False, indent=1))
    return 0


def cmd_check(a: argparse.Namespace) -> int:
    run = Path(a.run_dir).expanduser().resolve()
    brief_path = run / "review" / "brief.md"
    if not brief_path.is_file():
        print(json.dumps({"ok": False, "reason": "review/brief.md not found"}), file=sys.stderr)
        return 1
    text = brief_path.read_text(encoding="utf-8")
    allow = set(a.allow or [])
    warnings = []

    ctx = re.search(r"^## 사용 맥락\n(.*?)(?=^## )", text, re.M | re.S)
    ctx_text = ctx.group(1) if ctx else ""
    for n, line in enumerate(ctx_text.splitlines(), 1):
        if re.match(r"^(#|##|#{4,}) ", line):
            warnings.append({"kind": "사용 맥락 제목 수준", "text": line.strip(),
                             "hint": "사용 맥락 안에서는 ### 항목 제목만 쓴다"})
    sections = dict(re.findall(r"^### (.+?)\n(.*?)(?=^### |\Z)", ctx_text, re.M | re.S))
    for name in REQUIRED_SECTIONS:
        if name not in sections:
            warnings.append({"kind": "사용 맥락 누락", "section": name})
    for name, body in sections.items():
        body = body.strip()
        lines = [l.strip() for l in body.splitlines() if l.strip()]
        if not lines:
            warnings.append({"kind": "사용 맥락 빈 값", "section": name})
        elif any(l.startswith("<") or l.startswith("- <") for l in lines):
            warnings.append({"kind": "자리표시자 남음", "section": name})
        if "(확인 필요)" in body:
            warnings.append({"kind": "사용 맥락 확인 필요", "section": name})

    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("- target/"):
            continue
        for pat, kind in CONTEXT_PATTERNS:
            for m in re.finditer(pat, line):
                if any(w in m.group(0) or m.group(0) in w for w in allow):
                    continue
                warnings.append({"line": n, "kind": kind, "match": m.group(0), "text": line.strip()})
    print(json.dumps({"ok": True, "clean": not warnings, "warnings": warnings}, ensure_ascii=False, indent=1))
    return 0


def _text(v) -> str:
    if v is None:
        return ""
    return v.decode("utf-8", "replace") if isinstance(v, bytes) else v


def cmd_codex(a: argparse.Namespace) -> int:
    run = Path(a.run_dir).expanduser().resolve()
    review, out = run / "review", run / "out"
    out.mkdir(exist_ok=True)
    outp, log = out / "codex-review.md", out / "codex-review.log"
    binary = shutil.which("codex")
    if not binary:
        print(json.dumps({"ok": False, "reason": "codex not found in PATH"}), file=sys.stderr)
        return 1
    web = json.loads((run / "meta.json").read_text(encoding="utf-8")).get("web", False) if (run / "meta.json").is_file() else False
    brief = (review / "brief.md").read_text(encoding="utf-8")
    outp.unlink(missing_ok=True)
    cmd = [binary] + (["--search"] if web else [])
    cmd += ["exec", "-s", "read-only", "--ephemeral", "--skip-git-repo-check", "-C", str(review),
            "-c", f"model_reasoning_effort={a.effort}", "--disable", "hooks", "--disable", "memories",
            "-o", str(outp), "-"]
    started = time.time()
    try:
        proc = subprocess.run(cmd, input=brief, capture_output=True, text=True, timeout=a.timeout)
    except subprocess.TimeoutExpired as e:  # e.stdout/e.stderr는 text=True여도 bytes일 수 있다
        log.write_text(f"$ {' '.join(cmd)}\nTIMEOUT after {a.timeout}s\n--- stdout\n{_text(e.stdout)}\n--- stderr\n{_text(e.stderr)}",
                       encoding="utf-8")
        print(json.dumps({"ok": False, "reason": f"timeout {a.timeout}s", "log": str(log)}), file=sys.stderr)
        return 1
    except OSError as e:
        log.write_text(f"$ {' '.join(cmd)}\nOSError: {e}", encoding="utf-8")
        print(json.dumps({"ok": False, "reason": f"OSError: {e}", "log": str(log)}), file=sys.stderr)
        return 1
    elapsed = round(time.time() - started)
    log.write_text(f"$ {' '.join(cmd)}\nexit={proc.returncode} elapsed={elapsed}s\n"
                   f"--- stdout\n{proc.stdout}\n--- stderr\n{proc.stderr}", encoding="utf-8")
    if proc.returncode != 0 or not outp.exists() or outp.stat().st_size == 0:
        both = proc.stdout + proc.stderr
        limit = re.search(r"usage limit.*?(try again at [^.\n]+)", both)
        tail = " | ".join(proc.stderr.strip().splitlines()[-5:])
        reason = f"codex_usage_limit ({limit.group(1)})" if limit else (f"exit {proc.returncode}" if proc.returncode else "empty output")
        print(json.dumps({"ok": False, "reason": reason, "stderr_tail": tail, "log": str(log)}, ensure_ascii=False), file=sys.stderr)
        return 1
    text = outp.read_text(encoding="utf-8")
    print(json.dumps({"ok": True, "elapsed": f"{elapsed}s", "file": str(outp),
                      "major": len(re.findall(r"\[major\]", text, re.I)),
                      "minor": len(re.findall(r"\[minor\]", text, re.I))}, ensure_ascii=False, indent=1))
    return 0


def cmd_record(a: argparse.Namespace) -> int:
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    new = not HISTORY.exists()
    with HISTORY.open("a", encoding="utf-8") as f:
        if new:
            f.write("date\ttarget\tfirst_only_major\tsecond_only_major\tnote\n")
        second = "" if a.second_only_major is None else str(a.second_only_major)
        f.write(f"{dt.date.today().isoformat()}\t{a.target}\t{a.first_only_major}\t{second}\t{a.note or ''}\n")
    rows = HISTORY.read_text(encoding="utf-8").splitlines()[1:]
    recent = [r.split("\t") for r in rows if r.split("\t")[3] != ""][-2:]
    flag = len(recent) == 2 and all(r[2] == "0" for r in recent)
    print(json.dumps({"ok": True, "history": str(HISTORY), "rows": len(rows),
                      "two_consecutive_zero_first_only": flag}, ensure_ascii=False))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("init")
    pi.add_argument("run_dir")
    pi.add_argument("--about", required=True, help="대상이 무엇인지 한 줄")
    pi.add_argument("--context", required=True, help="사용 맥락 파일(assets/context-template.md를 채운 것)")
    pi.add_argument("--files", nargs="+", required=True)
    pi.add_argument("--web", action="store_true", help="두 리뷰어 모두 웹 조회 허용(공개 기술의 사실 주장이 있을 때)")
    pc = sub.add_parser("check")
    pc.add_argument("run_dir")
    pc.add_argument("--allow", nargs="*", help="산출물의 주제어라서 경고하지 않을 어구")
    px = sub.add_parser("codex")
    px.add_argument("run_dir")
    px.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh"])
    px.add_argument("--timeout", type=int, default=900)
    pr = sub.add_parser("record")
    pr.add_argument("--target", required=True)
    pr.add_argument("--first-only-major", type=int, required=True)
    pr.add_argument("--second-only-major", type=int, required=True)
    pr.add_argument("--note")
    a = p.parse_args()
    return {"init": cmd_init, "check": cmd_check, "codex": cmd_codex, "record": cmd_record}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
