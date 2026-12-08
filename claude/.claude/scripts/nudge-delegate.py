#!/usr/bin/env python3
"""PreToolUse 훅: 메인 세션이 큰 출력을 직접 받는 도구를 반복 호출하면 서브에이전트 위임을 안내한다.

메인 컨텍스트에 들어온 이미지·메트릭 결과는 세션이 끝날 때까지 매 호출 다시 읽힌다.
2026-12-08 측정(최근 메인 세션 60개)에서 PNG Read 335회, grafana·victoriametrics 조회
683회가 메인에서 일어났다. 한두 번의 조회는 메인에서 하는 게 싸므로, 세션별 같은 종류
3번째 호출부터 안내하고 이후 5번마다 다시 안내한다.

차단(deny)하지 않고 additionalContext만 넣는다. 훅은 맥락을 모르므로, 사용자와 함께 보는
시각 QA까지 막으면 작업이 멈추기 때문이다. 안내를 무시하는 비율이 높으면 출력 JSON을
permissionDecision "deny"로 바꿔 차단형으로 올린다.

알려진 한계:
- 병렬 도구 호출이 동시에 상태 파일을 쓰면 횟수가 한두 번 틀릴 수 있다(안내 시점만 밀림).
- 사용자와 함께 보는 시각 QA에서도 안내가 뜬다. 소음이면 NUDGE_THRESHOLD를 올린다.
- 서브에이전트 판별은 훅 입력의 agent_id에 기댄다. 필드 이름이 바뀌면 서브에이전트
  안에서도 안내가 뜬다(차단이 아니므로 작업은 멈추지 않는다).

stdin: 훅 JSON. 안내할 때만 stdout에 hookSpecificOutput JSON을 쓴다. 항상 exit 0.
"""
import json
import re
import sys
import tempfile
from pathlib import Path

NUDGE_THRESHOLD = 3
NUDGE_REPEAT_EVERY = 5
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp")
METRICS_TOOL_PREFIXES = ("mcp__grafana__", "mcp__victoriametrics")
SCREENSHOT_TOOLS = {"mcp__playwright__browser_take_screenshot"}
CHROME_COMPUTER_TOOL = "mcp__claude-in-chrome__computer"
STATE_DIR = Path(tempfile.gettempdir()) / "claude-nudge-delegate"
SAFE_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]+$")

NUDGE_MESSAGES = {
    "image": (
        "이 세션의 메인 컨텍스트에서 이미지를 {count}번째 받습니다. 이미지는 세션 끝까지 매 호출 다시 읽힙니다. "
        "남은 스크린샷 확인은 서브에이전트에 맡기고 판정과 스크린샷 경로만 돌려받으세요. "
        "사용자와 함께 보는 이미지라면 그대로 진행해도 됩니다."
    ),
    "metrics": (
        "이 세션의 메인 컨텍스트에서 메트릭·로그 조회가 {count}번째입니다. 조회 결과는 세션 끝까지 매 호출 다시 읽힙니다. "
        "남은 조회는 서브에이전트에 맡기고 판정과 쿼리만 돌려받으세요."
    ),
}


def classify_call(tool_name: str, tool_input: dict) -> str | None:
    """도구 호출을 위임 안내 대상 종류("image", "metrics")로 나눈다. 대상이 아니면 None."""
    if tool_name == "Read":
        file_path = str(tool_input.get("file_path", "")).lower()
        return "image" if file_path.endswith(IMAGE_SUFFIXES) else None
    if tool_name in SCREENSHOT_TOOLS:
        return "image"
    if tool_name == CHROME_COMPUTER_TOOL:
        return "image" if tool_input.get("action") == "screenshot" else None
    if tool_name.startswith(METRICS_TOOL_PREFIXES):
        return "metrics"
    return None


def is_nudge_turn(call_count: int) -> bool:
    if call_count < NUDGE_THRESHOLD:
        return False
    return (call_count - NUDGE_THRESHOLD) % NUDGE_REPEAT_EVERY == 0


def increment_call_count(session_id: str, category: str) -> int:
    """세션·종류별 호출 횟수를 1 올리고 올린 값을 돌려준다(이름대로 쓰기가 일어난다)."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state_path = STATE_DIR / f"{session_id}.json"
    counts = json.loads(state_path.read_text()) if state_path.exists() else {}
    counts[category] = counts.get(category, 0) + 1
    state_path.write_text(json.dumps(counts))
    return counts[category]


def main() -> None:
    hook_input = json.load(sys.stdin)
    if hook_input.get("agent_id"):
        return  # 서브에이전트 안의 호출은 이미 위임된 것이다
    session_id = str(hook_input.get("session_id", ""))
    if not SAFE_SESSION_ID.match(session_id):
        return
    category = classify_call(str(hook_input.get("tool_name", "")), hook_input.get("tool_input") or {})
    if category is None:
        return
    call_count = increment_call_count(session_id, category)
    if not is_nudge_turn(call_count):
        return
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "additionalContext": NUDGE_MESSAGES[category].format(count=call_count),
        }
    }, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # 안내용 훅의 실패가 도구 실행을 막으면 안 된다
    sys.exit(0)
