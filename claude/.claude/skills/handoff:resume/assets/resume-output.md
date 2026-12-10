# Resume 출력 템플릿

```
▶️ 인계 복원 ({saved_time} → {now_time}, {elapsed} 경과)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
사유: {reason} ({mode})
저장 위치: {cwd} ({branch})

🔄 열린 작업
{task_items}

✅ 이전 완료
{completed_items}

📋 그 밖의 할 일
{next_items}

📝 메모
{notes}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## 섹션 규칙

- 항목이 없는 섹션은 출력하지 않는다
- `task_items`는 번호 목록: `{n}. **{title}** [{status}]: {context 한 줄}` 다음 줄에 `   다음: {next 첫 항목}`
  - 작업이 2개 이상이면 마지막에 `"N번 이어가자"로 바로 시작할 수 있습니다` 한 줄
  - `status: stale`이면 제목 뒤에 `(확인 필요)`
- `completed`, `next`는 `- {item}`. `completed`가 5개를 넘으면 최근 5개만
- resume은 handoff를 consume하지 않는다
