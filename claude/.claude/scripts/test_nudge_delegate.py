#!/usr/bin/env python3
"""nudge-delegate.py 회귀 테스트.

이미지·메트릭 호출만 세고, 서브에이전트 호출은 건너뛰며, 3번째와 이후 5번마다만 안내하는지 보호한다.
실행: python3 test_nudge_delegate.py   (성공 시 exit 0)
"""
import importlib.util
import json
import os
import subprocess
import sys
import uuid

_HERE = os.path.dirname(os.path.abspath(__file__))
_SCRIPT = os.path.join(_HERE, "nudge-delegate.py")
_SPEC = importlib.util.spec_from_file_location("nudge", _SCRIPT)
m = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(m)

CLASSIFY_CASES = [
    (("Read", {"file_path": "/tmp/shot.PNG"}), "image"),
    (("Read", {"file_path": "/tmp/a.jpg"}), "image"),
    (("Read", {"file_path": "/tmp/a.md"}), None),
    (("mcp__playwright__browser_take_screenshot", {}), "image"),
    (("mcp__playwright__browser_snapshot", {}), None),
    (("mcp__claude-in-chrome__computer", {"action": "screenshot"}), "image"),
    (("mcp__claude-in-chrome__computer", {"action": "left_click"}), None),
    (("mcp__grafana__query_loki_logs", {}), "metrics"),
    (("mcp__victoriametrics-prod__query", {}), "metrics"),
    (("Bash", {"command": "ls"}), None),
]

NUDGE_TURNS = {3, 8, 13}


def run_hook(payload: dict) -> str:
    result = subprocess.run(
        [sys.executable, _SCRIPT], input=json.dumps(payload), capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def main() -> None:
    for (tool_name, tool_input), expected in CLASSIFY_CASES:
        actual = m.classify_call(tool_name, tool_input)
        assert actual == expected, f"classify_call({tool_name}, {tool_input}) = {actual}, want {expected}"

    for call_count in range(1, 15):
        assert m.is_nudge_turn(call_count) == (call_count in NUDGE_TURNS), f"is_nudge_turn({call_count})"

    session_id = f"test-{uuid.uuid4()}"
    image_read = {"session_id": session_id, "tool_name": "Read", "tool_input": {"file_path": "/tmp/s.png"}}
    outputs = [run_hook(image_read) for _ in range(3)]
    assert outputs[:2] == ["", ""], outputs
    nudge = json.loads(outputs[2])["hookSpecificOutput"]
    assert nudge["hookEventName"] == "PreToolUse" and "3번째" in nudge["additionalContext"], nudge

    subagent_session = f"test-{uuid.uuid4()}"
    subagent_read = {**image_read, "session_id": subagent_session, "agent_id": "a1"}
    assert all(run_hook(subagent_read) == "" for _ in range(4)), "subagent call must not nudge"
    assert not (m.STATE_DIR / f"{subagent_session}.json").exists(), "subagent call must not be counted"

    assert run_hook({**image_read, "session_id": "../etc"}) == "", "unsafe session_id must be ignored"
    bad = subprocess.run([sys.executable, _SCRIPT], input="not json", capture_output=True, text=True)
    assert bad.returncode == 0 and bad.stdout == "", "broken input must fail open"

    (m.STATE_DIR / f"{session_id}.json").unlink()
    print("ok")


if __name__ == "__main__":
    main()
