---
name: handoff:pause
description: 작업 인계 스킬. 자리 비움과 다른 세션 인계 모두, 열린 작업마다 목표·현재 상태·흐름·결정과 이유·사실·산출물·작업 위치·열린 질문·함정·다음 할 것·새 세션 시작 프롬프트를 기록하고 작업별 인계 문서(~/.claude/handoffs/<id>.md)를 만든다. 복원은 handoff:resume. 사용 시점: (1) 자리 비움, (2) 새 세션에서 이어 갈 때, (3) 컨텍스트가 길어 새 세션으로 넘길 때, (4) 다른 에이전트에게 넘길 때. 트리거 키워드: "자리 비움", "점심", "외출", "퇴근", "pause", "handoff", "인계", "다른 세션에서 이어", "새 세션으로 넘겨", "/handoff:pause".
model: sonnet
allowed-tools:
  - Bash(python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py *)
  - Bash(python3 /Users/changhwan/.claude/skills/daily:start/scripts/extract-work.py *)
  - Write(/Users/changhwan/.claude/tmp/handoff-payload.json)
---

# Handoff Pause Skill

열려 있는 모든 작업을 "다른 세션이 이 대화를 보지 않고도 이어 갈 수 있는" 수준으로 기록한다.
기준은 하나다: **새 세션이 인계 문서 하나만 읽고 첫 행동을 정할 수 있는가.**

---

## 모드

| 모드 | 언제 | 차이 |
|------|------|------|
| `pause` (기본) | 자리 비움, 같은 세션으로 돌아올 가능성이 큼 | 요약 중심이어도 된다 |
| `handoff` | 새 세션·다른 에이전트로 넘김, "인계", "다른 세션에서 이어" | 모든 필드를 채우고 `resume_prompt`를 반드시 쓴다 |

사용자 메시지로 판단하고, 모호하면 `handoff`로 둔다(정보가 넘쳐서 생기는 손해보다 모자라서 생기는 손해가 크다).

---

## Step 1: 컨텍스트 수집 (병렬)

아래 세 가지를 **동시에** 실행한다.

1. **현재 대화 분석**: 작업(task) 단위로 나눠 Step 2 스키마의 필드를 채운다. 성격이 다른 일은 별도 task로 둔다.
2. **다른 세션 작업 추출**:
   ```bash
   python3 /Users/changhwan/.claude/skills/daily:start/scripts/extract-work.py --date today
   ```
   - 현재 세션의 대화 기록 파일은 결과에서 `cwd`가 지금 작업 위치와 같고 가장 최근인 항목의 `file`, `session_id`다. `source.transcript`, `source.session_id`에 넣는다
   - 다른 세션에서 열린 작업은 짧은 task로 추가한다(`title` 앞에 `[다른 세션]`, `refs`에 그 세션 `file`)
3. **기존 pending handoff 로드**:
   ```bash
   python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py load
   ```
   `ok: true`면 아래 병합 규칙을 적용한다(버리지 않는다).

### 병합 규칙

handoff는 "지금 열려 있는 모든 작업"의 단일 뷰다. 서로 다른 시점에 저장한 작업이 덮어쓰기로 사라지지 않게 한다.

- 같은 작업(의미 기준, 보통 같은 `id`)이 양쪽에 있으면 새 내용으로 갱신하되, 기존의 `decisions`, `findings`, `artifacts`, `history`는 합친다(중복 제거)
- 이번 세션과 무관한 기존 task는 그대로 승계한다. `history`에 `YYYY-MM-DD 승계`를 추가한다
- 이번 세션에서 끝난 기존 task는 최상위 `completed`로 옮긴다
- 오래돼 유효성이 불명한 task는 지우지 않고 `status: "stale"`, `pitfalls`에 `[확인 필요] 마지막 갱신 YYYY-MM-DD`
- v1 handoff(`in_progress`만 있는 형식)는 `load`가 v2로 변환해 돌려주므로 그대로 병합한다

## Step 2: 페이로드 작성

Write 도구로 `/Users/changhwan/.claude/tmp/handoff-payload.json`을 쓴다.

형식과 필드별 예시는 `assets/payload-example.json`을 Read해서 따른다. 최상위 키: `source`(session_id, transcript), `tasks[]`, `completed`, `next`, `notes`. task 키: `id`, `title`, `status`(in_progress, blocked, waiting, stale), `cwd`, `goal`(완료 조건), `background`, `context`(현재 상태), `history`, `decisions[{decision, why}]`, `findings`, `artifacts[{title, path 또는 url}]`, `files`, `refs`, `open_questions`, `pitfalls`, `next`, `resume_prompt`.

### 필드 작성 기준

- **채울 수 없는 필드는 빈 값으로 둔다.** 추측으로 채우지 않는다. 추정은 `findings`에 "(추정)", 원인 미확인은 "(원인 미확인)"이라고 쓴다
- **경로는 전부 절대 경로**로 쓴다. 세션 scratchpad에 있는 산출물은 재부팅 때 사라질 수 있으므로 `pitfalls`에 적거나, 남겨야 하면 사용자에게 옮길 위치를 묻는다
- **사용자 선호와 교정**(이번 세션에서 "이렇게 하지 마"라고 한 것)은 `pitfalls`에 넣는다. 새 세션이 같은 실수를 반복하지 않게 하는 가장 값진 정보다
- **대화 원문에만 있는 자료**(붙여 넣은 스크린샷, 외부 대화 내용)는 핵심을 `background`나 `findings`에 옮겨 적는다. 새 세션은 이미지를 볼 수 없다
- **커밋 안 된 변경**이 있으면 `context`에 무엇이 미커밋인지 쓴다(스크립트가 `source.dirty_files`를 자동으로 붙인다)
- `resume_prompt` 예시: `"ARTEX 도입 검토 이어서 하자. ~/.claude/handoffs/artex-pentest-review.md 읽고 next 첫 항목부터 진행"`

### 프로젝트 메모리 연계

task가 오늘 안에 끝나지 않을 장기 작업이고 auto-memory 디렉터리가 있으면, 해당 `project_*` 메모리 파일을 만들거나 갱신하고(사실·결정·진행 상태만, 규칙 문장 금지) 그 파일명을 `refs`에 넣는다. 이미 있으면 갱신만 한다. handoff는 14일 아카이브 대상이지만 메모리는 남는다.

## Step 3: 저장

사유(`--reason`)는 사용자 메시지에서 뽑는다(없으면 "자리 비움", handoff 모드면 "세션 인계").

```bash
python3 /Users/changhwan/.claude/skills/handoff:pause/scripts/handoff.py save --mode pause|handoff --reason "사유" --data /Users/changhwan/.claude/tmp/handoff-payload.json
```

스크립트가 하는 일: cwd·git 브랜치·HEAD·미커밋 파일 자동 기록, `~/.claude/tmp/handoff-latest.json`과 요약 `handoff-latest.md` 저장, task별 `~/.claude/handoffs/<id>.md` 생성, 14일 지난 아카이브 삭제, payload 삭제. `task id 중복` 에러가 나면 병합하거나 id를 바꿔 다시 저장한다.

## Step 4: 검증과 출력

1. 저장 결과의 `task_docs` 중 이번 세션의 주 작업 문서를 Read해서 "이 문서만 보고 첫 행동을 정할 수 있는가"를 확인한다. `goal`, `context`, `next` 첫 항목 중 비어 있거나 모호한 것이 있으면 Step 2로 돌아가 보완한다
2. `assets/pause-output.md` 형식으로 출력한다

---

## 파일 수명주기

| 파일 | 역할 | 수명 |
|------|------|------|
| `~/.claude/tmp/handoff-latest.json` | resume이 읽는 단일 뷰 | save가 덮어씀 |
| `~/.claude/tmp/handoff-latest.md` | 사람이 읽는 전체 요약 | save·consume가 갱신 |
| `~/.claude/handoffs/<id>.md` | task별 인계 문서. 새 세션이 Read하는 정본 | 자동 삭제 없음. 같은 id면 덮어씀 |
| `~/.claude/tmp/handoff-YYYY-MM-DD-HHMM.json` | 저장 시점 불변 스냅샷 | 14일 후 save 때 삭제. `status`는 박제값이라 신뢰하지 않음 |
| `~/.claude/tmp/handoff-payload.json` | save 입력 | save 성공 시 삭제(stale 재사용 방지) |

## Edge Cases

| 상황 | 처리 |
|------|------|
| 이미 pending인데 다시 저장 | 병합 규칙으로 승계 후 저장. save가 기존 것을 consumed로 바꾸지만 내용은 이미 병합돼 있다 |
| 대화가 거의 없는 세션 | extract-work.py 결과와 기존 pending 병합만으로 저장 |
| 작업 하나만 넘기고 싶다고 함 | 다른 task도 승계는 하되, 출력과 `resume_prompt`는 그 task 중심으로 |
| 사유 미제공 | pause는 "자리 비움", handoff는 "세션 인계" |
