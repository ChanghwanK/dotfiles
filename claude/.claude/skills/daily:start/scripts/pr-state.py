#!/usr/bin/env python3
"""할 일에 걸린 PR의 지금 상태를 조회한다. 읽기만 한다.

사용법:
  python3 pr-state.py --todos <파일>

입력: notion-daily.py list-todos 출력, 또는 append-todos --tree에 넣을 JSON 배열
출력: PR 링크가 있는 미체크 할 일마다 {id, text, prs: [...]}. 조회에 실패한 PR은 state가 "unknown"이고 error가 붙는다

PR이 끝났다고 할 일이 끝난 것은 아니다(머지 뒤 확인 작업). 판정은 호출자가 한다.
절차의 정본: daily:start/references/todo-check.md
"""
import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PR_URL = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+")
GH_FIELDS = "state,title,isDraft,mergedAt,closedAt,reviewDecision,reviewRequests,mergeable"
GH_TIMEOUT_SECONDS = 30
MAX_PARALLEL = 6


def pr_urls(links):
    """링크 목록(문자열 또는 {"url"})에서 PR URL만 중복 없이 고른다."""
    raw = [l.get("url", "") if isinstance(l, dict) else str(l) for l in links or []]
    return list(dict.fromkeys(m.group(0) for m in map(PR_URL.match, raw) if m))


def open_todos_with_prs(todos):
    """미체크 할 일 중 PR 링크가 있는 것. children이 있으면 하위까지 본다."""
    found = []
    for todo in todos:
        urls = pr_urls(todo.get("links"))
        if urls and not todo.get("checked"):
            found.append({"id": todo.get("id"), "text": todo["text"], "urls": urls})
        found.extend(open_todos_with_prs(todo.get("children") or []))
    return found


def summarize_pr(url, raw):
    """gh 응답을 판정에 쓰는 값으로 줄인다."""
    return {
        "url": url,
        "state": raw["state"].lower(),
        "title": raw["title"],
        "draft": raw["isDraft"],
        "merged_at": raw["mergedAt"],
        "closed_at": raw["closedAt"],
        # 리뷰가 필수가 아닌 레포는 빈 문자열이 온다. "리뷰 대기"와 구분하려고 null로 둔다
        "review_decision": raw["reviewDecision"] or None,
        "review_requested": len(raw["reviewRequests"]),
        "mergeable": raw["mergeable"],
    }


def fetch_pr(url):
    try:
        res = subprocess.run(["gh", "pr", "view", url, "--json", GH_FIELDS],
                             capture_output=True, text=True, timeout=GH_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"url": url, "state": "unknown", "error": str(e)}
    if res.returncode != 0:
        return {"url": url, "state": "unknown", "error": res.stderr.strip()[:300]}
    return summarize_pr(url, json.loads(res.stdout))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--todos", required=True, help="list-todos 출력 파일 또는 append-todos 트리 파일")
    args = parser.parse_args()
    try:
        data = json.loads(Path(args.todos).read_text())
        targets = open_todos_with_prs(data["todos"] if isinstance(data, dict) else data)
    except (OSError, ValueError, KeyError) as e:
        print(json.dumps({"success": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        sys.exit(1)

    urls = list(dict.fromkeys(u for t in targets for u in t["urls"]))
    with ThreadPoolExecutor(max_workers=MAX_PARALLEL) as pool:
        by_url = dict(zip(urls, pool.map(fetch_pr, urls)))
    print(json.dumps({
        "success": True,
        "todos": [{"id": t["id"], "text": t["text"], "prs": [by_url[u] for u in t["urls"]]} for t in targets],
        "failed": [u for u in urls if by_url[u]["state"] == "unknown"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
