# Pause 출력 템플릿

```
⏸️ Handoff 저장 완료 ({time}, {mode})
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
사유: {reason}
작업 위치: {cwd} ({branch}, 미커밋 {dirty_count}건)

🔄 열린 작업
{task_items}

✅ 이번 세션 완료
{completed_items}

📋 그 밖의 할 일
{next_items}

📝 메모
{notes}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
같은 세션: `/handoff:resume` 또는 "돌아왔다"
새 세션: 아래 프롬프트를 첫 메시지로 붙여 넣기
```

{resume_prompt_block}

## 섹션 규칙

- 항목이 없는 섹션은 출력하지 않는다. 브랜치 정보가 없으면 괄호 부분을 생략한다
- `task_items`는 번호 목록: `{n}. **{title}** [{status}]: {context 한 줄}` 다음 줄에 `   문서: {task_doc 절대 경로}`
- `completed`, `next`는 `- {item}`
- `resume_prompt_block`: handoff 모드이거나 열린 작업이 1개면, 주 작업의 `resume_prompt`를 코드 블록으로 출력한다. 작업이 여러 개면 주 작업 것만 내고 나머지는 "N번 문서 경로를 주면 된다"고 한 줄로 안내한다
- `notes`가 비어 있으면 메모 섹션 생략
