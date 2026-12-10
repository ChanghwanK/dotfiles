---
name: handoff:resume
description: handoff:pause가 저장한 작업 인계를 복원한다. 열린 작업 목록을 보여 주고, 고른 작업의 인계 문서와 산출물을 읽어 다음 행동으로 이어 간다. 사용 시점: (1) 자리 비움 뒤 복귀, (2) 새 세션에서 이전 작업 이어 가기, (3) 다른 에이전트가 넘긴 작업 받기. 트리거 키워드: "돌아왔다", "복귀", "resume", "다시 시작", "이어서 하자", "인계 받아", "/handoff:resume".
model: sonnet
allowed-tools:
  - Bash(python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py *)
  - Read(/Users/changhwan/.claude/tmp/handoff-latest.json)
  - Read(/Users/changhwan/.claude/handoffs/*)
---

# Handoff Resume Skill

저장된 인계를 복원하고, 사용자가 고른 작업을 바로 이어 간다.

---

## Step 1: Handoff 로드

```bash
python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py load
```

- `ok: true` → Step 2
- `ok: false` → "저장된 handoff가 없습니다"라고 안내한다. 사용자가 작업 이름을 말했다면 `~/.claude/handoffs/`에서 비슷한 이름의 문서를 찾아 제안한다(pending이 소비돼도 문서는 남는다)

## Step 2: 목록 출력

`assets/resume-output.md` 형식으로 열린 작업 목록을 낸다(`elapsed`로 경과 시간 표시).

사용자가 이미 작업을 지정했으면(번호, id, 이름, 인계 문서 경로) 목록 출력 없이 Step 3으로 간다.

## Step 3: 고른 작업 복원

```bash
python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py load --task <id 또는 번호>
```

1. `task_doc`을 Read한다(인계 문서가 정본)
2. 작업 위치가 지금 cwd와 다르면 알린다. 브랜치·미커밋 파일이 기록돼 있으면 `git status`로 지금도 같은지 확인하고, 다르면 차이를 짚는다
3. `refs`의 메모리 파일, `artifacts`의 로컬 파일 중 다음 행동에 필요한 것만 Read한다(전부 읽지 않는다)
4. `pitfalls`와 `open_questions`를 먼저 짧게 짚고, `next` 첫 항목을 실행하거나 사용자 결정이 필요하면 묻는다

## 소비하지 않음 (중요)

resume은 handoff를 consume하지 않는다. 여러 작업 중 일부만 이어 가도 나머지가 다음 pause의 병합 대상에 남아야 하기 때문이다. resume을 여러 번 실행해도 같은 결과가 나오는 것이 의도된 동작이다.

사용자가 명시적으로 끝났다고 선언할 때만 consume한다.

```bash
# 작업 하나 종료 ("ARTEX 건 끝났어")
python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py consume --task <id>
# 전체 종료 ("handoff 다 끝났어", "handoff 정리해줘")
python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py consume
```

## Edge Cases

| 상황 | 처리 |
|------|------|
| pending 없음 | 안내 후 `~/.claude/handoffs/` 문서 검색 제안 |
| v1 handoff | `load`가 v2로 변환해 준다. 인계 문서가 없으면 `context`만으로 복원 |
| 산출물 경로가 사라짐 (scratchpad 등) | 사라졌다고 알리고 `history`, `findings`로 재구성 가능한 범위를 말한다 |
| 기록과 현재 git 상태가 다름 | 차이를 보여 주고 어느 쪽을 기준으로 할지 묻는다 |
| resume 반복 실행 | 같은 결과 재출력 (정상) |
