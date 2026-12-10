#!/usr/bin/env python3
"""TickTick 할 일과 Notion 일지 할 일의 완료 상태를 비교하고 짝을 원장에 기록한다.

외부 시스템에는 쓰지 않는다. 입력은 호출자가 읽어 둔 JSON 파일이고, 실제 체크는 호출자가 plan 결과대로 한다.
절차의 정본: daily:start/references/todo-sync.md
"""
import argparse
import json
import os
import sys
from pathlib import Path

DEFAULT_LEDGER = Path.home() / ".claude" / "todo-sync" / "ledger.json"


def bare_id(block_id):
    return str(block_id or "").replace("-", "").lower()


def ticktick_key(link):
    """체크리스트 항목 짝은 항목 id까지 있어야 하나로 정해진다."""
    return f"{link['ticktick_id']}/{link['item_id']}" if link.get("item_id") else link["ticktick_id"]


def normalize(text):
    """제목의 '#'은 TickTick 태그를 피하려고 뺀 것이라 비교에서 무시한다(예: '#383'과 '383')."""
    return " ".join(str(text or "").replace("#", "").split())


def title_action(title):
    """daily:start가 만든 할 일 제목은 '<주제> - <첫 행동>'이다. 형식이 다르면 None."""
    _, sep, action = str(title or "").partition(" - ")
    return normalize(action) if sep and action.strip() else None


def ticktick_states(tasks):
    """할 일을 앱에서 끝내도 체크리스트 항목은 풀린 채 남는다. 제목에 적힌 첫 행동은
    할 일과 함께 끝난 것으로 본다(나머지 항목은 끝났는지 알 수 없어 그대로 둔다)."""
    states = {}
    for task in tasks:
        done = bool(task["done"])
        states[task["id"]] = done
        action = title_action(task.get("title")) if done else None
        for item in task.get("items") or []:
            states[f"{task['id']}/{item['id']}"] = bool(item["done"]) or (
                action is not None and normalize(item.get("title")) == action)
    return states


def descendants(todos, index):
    """index 항목의 하위 할 일 전부.

    list-todos가 parent_id를 주면 부모 사슬로 찾는다. 프로젝트 토글은 체크 대상이 아니라 목록에서 빠지므로,
    깊이 순서로만 보면 토글 아래 주제가 바로 앞 주제의 하위로 잘못 잡힌다.
    parent_id가 없는 예전 출력은 "뒤따르는 더 깊은 항목"으로 본다."""
    root = todos[index]
    if "parent_id" in root:
        kids = {}
        for t in todos:
            kids.setdefault(bare_id(t.get("parent_id")), []).append(t)
        out, stack = [], list(reversed(kids.get(bare_id(root["id"]), [])))
        while stack:
            t = stack.pop()
            out.append(t)
            stack.extend(reversed(kids.get(bare_id(t["id"]), [])))
        return out
    out = []
    for todo in todos[index + 1:]:
        if todo["depth"] <= root["depth"]:
            break
        out.append(todo)
    return out


def classify(notion_done, ticktick_done, last):
    """한 짝의 조치를 정한다. last는 마지막으로 기록한 {notion, ticktick} 또는 None."""
    if notion_done == ticktick_done:
        return "in_sync"
    if last and last["notion"] == notion_done and last["ticktick"] == ticktick_done:
        return "declined"  # 사용자가 차이를 그대로 두기로 한 뒤 바뀐 것이 없다
    if last and last["notion"] and last["ticktick"]:
        return "reopened"  # 양쪽 완료였는데 한쪽이 풀렸다. 자동으로 다시 체크하면 사용자의 되돌림을 덮는다
    return "check_notion" if ticktick_done else "complete_ticktick"


def build_plan(day, todos, tasks):
    """입력만으로 조치 목록을 만드는 순수 함수."""
    states = ticktick_states(tasks)
    task_by_id = {t["id"]: t for t in tasks}
    index_of = {bare_id(t["id"]): i for i, t in enumerate(todos)}
    plan = {k: [] for k in ("check_notion", "complete_ticktick", "confirm", "in_sync", "declined", "missing")}

    decided = []
    for link in day.get("links", []):
        key, block = ticktick_key(link), bare_id(link["block_id"])
        if link.get("dropped"):  # TickTick에서 지워 일지에서도 뺀 짝. 다시 보이지 않는다
            continue
        if key not in states or block not in index_of:
            side = "ticktick" if key not in states else "notion"
            plan["missing"].append(dict(link, missing_in=side))
            continue
        todo = todos[index_of[block]]
        decided.append((link, todo, classify(bool(todo["checked"]), states[key], link.get("last"))))

    will_check = {bare_id(l["block_id"]) for l, _, a in decided if a == "check_notion"}
    will_complete = {ticktick_key(l) for l, _, a in decided if a == "complete_ticktick"}

    for link, todo, action in decided:
        entry = {k: link.get(k) for k in ("block_id", "ticktick_id", "item_id", "project_id")}
        entry["notion_text"] = todo["text"]
        entry["ticktick_title"] = link.get("title")
        if action == "reopened":
            plan["confirm"].append(dict(entry, reason="reopened", notion_done=bool(todo["checked"])))
            continue
        if action in ("check_notion", "complete_ticktick"):
            open_subs = [d["text"] for d in descendants(todos, index_of[bare_id(link["block_id"])])
                         if not d["checked"] and bare_id(d["id"]) not in will_check]
            if not link.get("item_id") and action == "complete_ticktick":
                open_subs += [i["title"] for i in task_by_id[link["ticktick_id"]].get("items") or []
                              if not i["done"] and f"{link['ticktick_id']}/{i['id']}" not in will_complete]
            if open_subs:  # 상위만 완료된 것인지, 하위까지 끝난 것인지 데이터로는 알 수 없다
                subs = list(dict.fromkeys(open_subs))
                if action == "check_notion" and not link.get("item_id"):
                    # TickTick에서 할 일 자체를 끝냈다. 주제는 따라 체크하고 남은 하위만 묻는다
                    plan["check_notion"].append(entry)
                    plan["confirm"].append(dict(entry, reason="open_subtasks", action="subtasks_only",
                                                open_subtasks=subs))
                else:
                    plan["confirm"].append(dict(entry, reason="open_subtasks", action=action,
                                                open_subtasks=subs))
                continue
        plan[action].append(entry)

    linked_tasks = {l["ticktick_id"] for l in day.get("links", [])}
    linked_blocks = {bare_id(l["block_id"]) for l in day.get("links", [])}
    ignored = set(day.get("ignored", []))
    plan["unlinked_ticktick"] = [t for t in tasks if t["id"] not in linked_tasks and t["id"] not in ignored]
    plan["unlinked_notion"] = [t for t in todos if bare_id(t["id"]) not in linked_blocks]
    return plan


def add_links(day, pairs, replace=False):
    """짝을 더한 새 day를 돌려준다. 같은 짝은 건너뛰고, 한 블록을 두 할 일에 묶으면 거절한다.
    replace면 같은 블록이나 같은 할 일의 기존 짝을 지우고 새 짝으로 바꾼다(기존 짝의 할 일을 지운 경우)."""
    links = list(day.get("links", []))
    for pair in pairs:
        link = {k: pair.get(k) for k in ("block_id", "ticktick_id", "item_id", "project_id", "title")}
        if not link["block_id"] or not link["ticktick_id"]:
            raise ValueError(f"block_id와 ticktick_id가 필요합니다: {pair}")
        same_block = next((l for l in links if bare_id(l["block_id"]) == bare_id(link["block_id"])), None)
        same_task = next((l for l in links if ticktick_key(l) == ticktick_key(link)), None)
        if same_block and same_block is same_task:
            continue
        if (same_block or same_task) and not replace:
            raise ValueError(f"이미 다른 짝이 있습니다: {link['title'] or ticktick_key(link)}. "
                             "일부인 일은 그 주제의 하위 할 일로 추가한 뒤 그 블록과 묶으십시오. "
                             "기존 짝의 할 일이 missing이면 --replace로 바꾸십시오")
        links = [l for l in links if l is not same_block and l is not same_task]
        links.append(link)
    return dict(day, links=links)


def record_states(day, todos, tasks, declined):
    """다시 읽은 실제 상태를 기록한다. 어긋난 짝은 사용자가 그대로 두기로 한 것(declined)만 기록해
    쓰기에 실패한 짝이 다음 실행에서 다시 대상이 되게 한다."""
    states = ticktick_states(tasks)
    checked = {bare_id(t["id"]): bool(t["checked"]) for t in todos}
    links = []
    for link in day.get("links", []):
        key, block = ticktick_key(link), bare_id(link["block_id"])
        if key in states and block in checked and (states[key] == checked[block] or key in declined):
            link = dict(link, last={"notion": checked[block], "ticktick": states[key]})
        links.append(link)
    return dict(day, links=links)


def linked_tasks(ledger, since, dropped):
    """since(YYYY-MM-DD) 이후 일지와 짝이 된 TickTick 할 일을 할 일 단위로 모은다.

    dropped=False: 아직 지운 것으로 적지 않은 할 일(TickTick에서 사라졌는지 호출자가 확인할 대상).
    dropped=True: 지운 것으로 적은 할 일(하루 시작이 같은 일을 다시 만들지 않게 본다).
    blocks는 날짜별 일지 블록, titles는 주제와 하위 할 일 글이다(짝이 없는 날의 일지에서 같은 글을 찾는 데 쓴다)."""
    out = {}
    for date, day in sorted(ledger.get("days", {}).items()):
        if date < since:
            continue
        for l in day.get("links", []):
            if bool(l.get("dropped")) != dropped:
                continue
            e = out.setdefault(l["ticktick_id"], {"ticktick_id": l["ticktick_id"], "project_id": l.get("project_id"),
                                                  "dropped": l.get("dropped"), "topic": None, "titles": [], "blocks": []})
            if not l.get("item_id"):
                e["topic"] = l.get("title")
            if l.get("title") and l["title"] not in e["titles"]:
                e["titles"].append(l["title"])
            e["blocks"].append({"date": date, "block_id": l["block_id"], "item_id": l.get("item_id")})
    return list(out.values())


def drop_tasks(ledger, task_ids, today):
    """TickTick에서 지운 할 일의 짝 전부(모든 날짜)에 dropped 날짜를 적는다. 고친 짝 수를 돌려준다."""
    ids, known, count = set(task_ids), set(), 0
    for day in ledger.get("days", {}).values():
        for l in day.get("links", []):
            if l["ticktick_id"] in ids:
                known.add(l["ticktick_id"])
                if not l.get("dropped"):
                    l["dropped"] = today
                    count += 1
    if ids - known:
        raise ValueError(f"원장에 짝이 없는 ticktick_id: {sorted(ids - known)}")
    return count


def load_ledger(path):
    return json.loads(path.read_text()) if path.exists() else {"days": {}}


def save_ledger(path, ledger):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(ledger, ensure_ascii=False, indent=2))
    os.replace(tmp, path)  # 쓰는 도중 끊겨도 기존 원장이 남는다


def read_inputs(args):
    todos = json.loads(Path(args.notion).read_text())
    tasks = json.loads(Path(args.ticktick).read_text())
    return todos["todos"] if isinstance(todos, dict) else todos, tasks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "record"):
        p = sub.add_parser(name)
        p.add_argument("--date", required=True, help="일지 날짜 YYYY-MM-DD")
        p.add_argument("--notion", required=True, help="notion-daily.py list-todos 출력 파일")
        p.add_argument("--ticktick", required=True,
                       help='[{"id","project_id","title","done","items":[{"id","title","done"}]}] 파일')
        if name == "record":
            p.add_argument("--declined", default="[]", help="차이를 그대로 두기로 한 ticktick_id 또는 ticktick_id/item_id 배열")
    p = sub.add_parser("link")
    p.add_argument("--date", required=True)
    p.add_argument("--pairs", default="[]", help='[{"block_id","ticktick_id","item_id"?,"project_id","title"}]')
    p.add_argument("--ignore", default="[]", help="일지에 남기지 않기로 한 ticktick_id 배열")
    p.add_argument("--replace", action="store_true", help="같은 블록·할 일의 기존 짝을 새 짝으로 바꾼다")
    p = sub.add_parser("linked", help="최근 일지와 짝이 된 TickTick 할 일(지운 것으로 적지 않은 것)")
    p.add_argument("--since", required=True, help="이 일지 날짜(YYYY-MM-DD)부터")
    p = sub.add_parser("dropped", help="최근 일지에서 지운 것으로 적은 할 일")
    p.add_argument("--since", required=True, help="이 일지 날짜(YYYY-MM-DD)부터")
    p = sub.add_parser("drop", help="TickTick에서 지운 할 일을 지운 것으로 적는다(모든 날짜의 짝)")
    p.add_argument("--ticktick-ids", required=True, help="지운 할 일 id 배열")
    p.add_argument("--today", required=True, help="지운 것을 확인한 날짜 YYYY-MM-DD")
    args = parser.parse_args()

    ledger = load_ledger(args.ledger)
    if args.command in ("linked", "dropped"):
        print(json.dumps({"success": True, "tasks": linked_tasks(ledger, args.since, args.command == "dropped")},
                         ensure_ascii=False, indent=2))
        return
    if args.command == "drop":
        try:
            count = drop_tasks(ledger, json.loads(args.ticktick_ids), args.today)
        except (ValueError, KeyError) as e:
            print(json.dumps({"success": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
            sys.exit(1)
        save_ledger(args.ledger, ledger)
        print(json.dumps({"success": True, "dropped_links": count}, ensure_ascii=False))
        return
    day = ledger["days"].get(args.date, {})
    try:
        if args.command == "plan":
            print(json.dumps({"success": True, **build_plan(day, *read_inputs(args))}, ensure_ascii=False, indent=2))
            return
        if args.command == "record":
            day = record_states(day, *read_inputs(args), set(json.loads(args.declined)))
        else:
            day = add_links(day, json.loads(args.pairs), replace=args.replace)
            day["ignored"] = sorted(set(day.get("ignored", [])) | set(json.loads(args.ignore)))
    except (ValueError, KeyError, OSError) as e:
        print(json.dumps({"success": False, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        sys.exit(1)
    ledger["days"][args.date] = day
    save_ledger(args.ledger, ledger)
    print(json.dumps({"success": True, "links": len(day.get("links", [])),
                      "ignored": len(day.get("ignored", []))}, ensure_ascii=False))


if __name__ == "__main__":
    main()
