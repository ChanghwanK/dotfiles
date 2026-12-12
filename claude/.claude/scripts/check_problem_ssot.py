#!/usr/bin/env python3
"""문제 쓰는 법의 정본(~/workspace/agent-plugins/cstack/docs/hypothesis-first.md "문제")과 창구의 연결을 검사한다.

검사하는 것:
- 정본에 `## 문제` 절과 필수 하위 절이 줄 단위로 정확히 있는가
- 정본 "창구별 배치" 아래 "포인터를 두는 파일" 목록의 파일이 모두 있고, 정본 포인터를 갖고 있는가
- 정본에서 옮겨 간 규칙 문장(STALE)이 창구에 다시 나타나지 않는가
- 게이트 표(G1~G5)가 정본 밖의 창구에 다시 적혀 있지 않은가

검사하지 못하는 것(정본을 고칠 때 사람이 리뷰로 본다):
- 창구가 정본과 다른 뜻으로 말하는 내용상 모순
- 배치표의 칸 설명과 창구 파일의 실제 칸 배치가 맞는지
- 예시 문장이 규칙을 지키는지

exit 0: 통과, exit 1: 실패.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path.home() / ".claude"
CANON = pathlib.Path.home() / "workspace/agent-plugins/cstack/docs/hypothesis-first.md"
POINTER = re.compile(r'hypothesis-first\.md`? "문제"')
SECTION = "## 문제"
SUBSECTIONS = ["### 원칙", "### 구성 요소", "### 줄여 쓰는 경우", "### 문제 검증 게이트", "### 창구별 배치"]
FILE_LIST_MARK = "포인터를 두는 파일"
STALE = ["경계·장치·절차의 결함을 현재형으로 쓴다", "표준 용어(장애 격리 실패"]
GATE_ROW = re.compile(r"^\|\s*[AG][1-5]\s*\|", re.M)


def canon_section(lines):
    """`## 문제` 절의 줄만 돌려준다."""
    try:
        start = lines.index(SECTION)
    except ValueError:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start:end]


def channel_files(section):
    """'포인터를 두는 파일' 문단 아래 불릿의 경로 목록."""
    idx = next((i for i, line in enumerate(section) if line.startswith(FILE_LIST_MARK)), None)
    if idx is None:
        return None
    files = []
    for line in section[idx + 1:]:
        if line.startswith("- `"):
            files.append(line.split("`")[1])
        elif line.strip() and files:
            break
    return files


def main() -> int:
    problems = []
    section = canon_section(CANON.read_text().splitlines())
    if section is None:
        print(f"FAIL 정본에 '{SECTION}' 절이 없다")
        return 1
    for heading in SUBSECTIONS:
        if heading not in section:
            problems.append(f"정본 '{SECTION}' 절에 '{heading}' 하위 절이 없다")
    files = channel_files(section)
    if not files:
        problems.append(f"정본에 '{FILE_LIST_MARK}' 목록이 없거나 비어 있다")
        files = []
    for rel in files:
        path = pathlib.Path(rel).expanduser()  # ~로 시작하면 플러그인 등 ~/.claude 밖의 파일
        if not path.is_absolute():
            path = ROOT / rel
        if not path.exists():
            problems.append(f"파일이 없다: {rel}")
            continue
        text = path.read_text()
        if not POINTER.search(text):
            problems.append(f"정본 포인터가 없다: {rel}")
        for phrase in STALE:
            if phrase in text:
                problems.append(f"정본으로 옮긴 규칙을 다시 정의한다: '{phrase}' ({rel})")
        if GATE_ROW.search(text):
            problems.append(f"문제 검증 게이트 표를 다시 적었다(정본에만 둔다): {rel}")
    for line in problems:
        print("FAIL", line)
    if not problems:
        print(f"OK 정본 절 {len(SUBSECTIONS)}개, 창구 파일 {len(files)}개가 정본을 가리킨다")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
