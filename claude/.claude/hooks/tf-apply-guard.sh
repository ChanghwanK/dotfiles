#!/bin/bash
# PreToolUse(Bash) 진입점. 판정 본문은 tf_apply_guard.py(차단 대상·한계는 그 파일 docstring).
# 한계: 문자열 검사라 변수 치환, eval, python subprocess를 거친 실행은 못 막는다.
exec python3 "$HOME/.claude/hooks/tf_apply_guard.py"
