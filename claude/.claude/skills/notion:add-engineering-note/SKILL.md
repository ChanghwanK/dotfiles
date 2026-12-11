---
name: notion:add-engineering-note
description: Notion Engineering DB에 업무 노트를 만드는 스킬. 사용자가 실행하는 /grill-me 인터뷰와 to-tech-spec으로 내용을 확정해 템플릿에 저장하고, 연결된 Task의 문제·근본 원인·기대 가치를 노트에 맞춘다. 사용 시점: (1) 설계 대화 결과를 Notion에 정리, (2) 의사결정 문서화, (3) 기술 검토·이슈 분석 노트 작성. 트리거 키워드: "업무 노트", "engineering note", "eng-note", "노트 생성", "엔지니어링 노트 써줘", "노션에 정리해줘", "설계 내용 노션에".
model: sonnet
allowed-tools:
  - Bash(python3 /Users/changhwan/.claude/skills/notion:add-engineering-note/scripts/notion-eng-note.py *)
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py read-page *)
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py update-why *)
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py append-content *)
  - Skill
  - Write
---

# Engineering Note Skill

설계·의사결정 작업을 **인터뷰(사용자가 `/grill-me` 실행) → 스펙 확정(to-tech-spec) → 노트 저장** 순서로 Engineering DB
업무 노트에 남긴다. 대화에서 나온 내용을 그대로 옮기지 않고, 인터뷰로 빈틈을 메우고 스펙 게이트로
검증한 결과를 저장하는 것이 목적이다.

---

## 핵심 원칙

- **노트가 최종본이다.** 문제/근본 원인/기대 가치는 Task에도 있지만(캡처 시점 이해), 노트를 쓰는 시점의
  정제된 내용이 최종본이다. 노트를 만들 때 연결된 Task의 같은 섹션을 `update-why`로 최종본으로 교체한다.
  이후 수정도 노트에서 한다. Task의 `작업 Context`는 캡처 기록이므로 건드리지 않는다.
- **템플릿이 구조의 단일 출처다.** 스크립트가 Notion 템플릿(`NOTE_TEMPLATE_ID`)을 적용하고 heading 아래를
  채운다. Claude는 sections JSON만 만든다. 목차는 템플릿의 네이티브 목차 블록이 자동으로 만든다.
- **추정으로 채우지 않는다.** 인터뷰·세션에 근거가 없는 섹션은 키를 생략해 템플릿의 빈 칸으로 둔다.
- 본문은 `~/.claude/docs/notion-writing-style.md`의 "쓰기 시점 체크리스트"를 초안 단계부터 적용한다:
  - 불릿 `레이블: 내용`은 레이블을 불릿 없는 평문 문단 `레이블:`로, 내용은 그 아래 최상위 불릿으로 쓴다.
  - 버전/태그/상태 전환은 "to" 대신 화살표(`→`)로 쓴다.
  - 여러 섹션에 같은 사실을 재진술하지 않는다. 한 사실은 가장 적합한 섹션에만 쓴다.
  - 불릿 목록은 결론·핵심 판단을 첫 불릿에 둔다.
  - 코드 블록은 실행형 명령어/설정 전체에만 쓰고, 강조는 볼드로 한다.
  - em dash/본문 이모지, "to"→화살표(숫자 버전·backtick 값 한정)는 쓰기 스크립트가 결정적 backstop을 건다.
- **PR 참조는 링크 멘션으로.** `PR #1234` 대신 실제 URL(`https://github.com/riiid/kubernetes/pull/1234`)을 붙인다.
- 스크립트만 호출한다. Notion MCP 도구는 쓰지 않는다(토큰 효율). 토큰은 `$NOTION_TOKEN`을 쓴다.
- 생성 후 URL을 반드시 출력한다.

---

## DB 스키마

**DB ID**: `17964745-3170-8030-bf01-e7f20a6e1bd7`

| 속성 | 타입 | 옵션 |
|------|------|------|
| Title | title | - |
| Group | select | `#Study`, `#Article`, `#업무노트`, `#정리` |
| Created At | date | - |
| Task | relation | 개인 Task DB 관계 (반대편 속성: Task DB의 `Working Note`) |
| Task Status | rollup | Task의 `상태` (read-only, 자동) |

---

## 템플릿 구조와 sections 키

```
[📌 목차]
## 왜 이걸 해야하는가?  ### 문제 ← problem / ### 근본 원인 ← root_cause / ### 기대 가치 ← value
## 현재 상태와 목표     [ ### Before ← before | ### After ← after ]
                        ### 변경 사항 ← changes
                        [ ### Goals ← goals | ### Non Goals ← non_goals ]
## 설계                 ← design
## 실행 기록            ← plan (### 실행 계획), history (### 진행 기록)
## 작업 결과            ← result
```

- 섹션 제목이 H2/H3이므로 섹션 내용에는 heading을 `###`만 쓴다(스크립트가 H3 기준으로 보정한다).
- 2열(Before/After, Goals/Non Goals) 안의 불릿도 2단계 중첩까지 쓸 수 있다.
- `plan`이 있으면 `### 실행 계획` 체크박스 아래에 `### 진행 기록`이 생기고, 이후 기록은 `실행 기록` 섹션 끝에 쌓인다.

---

## 워크플로우

### Step 0: 연결할 Task 확정 + Task 본문 읽기

- 대화에 Task 링크나 page_id가 있으면 그대로 쓴다. `/grill-me` 인터뷰를 마치고 넘어왔는데 Task가 없으면 묻지 않고 `tasks:capture`를
  인터뷰 결과와 함께 호출해 Task를 만든 뒤 그 page_id로 진행한다. 그 외에 Task가 없으면 "이 노트를 연결할 Task가 있나요?"라고 한 번 묻는다.
  연결할 Task가 없는데 실제 업무라면 `tasks:capture`로 먼저 Task를 만들고 이어간다. 순수 학습/정리 노트만
  Task 없이 만든다.
- Task 본문을 읽어 캡처 시점의 문제/근본 원인/기대 가치와 `작업 Context`(확인한 사실, 관련 리소스, 검토한 것)를
  인터뷰의 출발점으로 삼는다.

```bash
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py read-page --page-id "<task-page-id>"
```

### Step 1: 인터뷰 (사용자가 `/grill-me` 실행)

`grill-me`는 `disable-model-invocation: true`라 Skill 도구로 부를 수 없다. 사용자가 직접 실행하게 안내하고 이번 턴을 마친다.

1. 아래 인터뷰 의제를 출력한다. `/grill-me`는 대화 맥락으로 인터뷰하므로, 의제가 대화에 있어야 질문에 반영된다.
   이미 확정된 축은 "확정됨"으로 표시하고 뺀다.
   - 문제·근본 원인: 현상이 아니라 핵심 문제인가(`~/.claude/docs/hypothesis-first.md` "문제"의 "원칙")
   - Before → After: 같은 축으로 대응되는가
   - Goals / Key Result / Non Goals: Goals는 개선 뒤의 모습인가, 작업 유형에 맞는 칸(Key Result 또는 완료 기준)을 골랐는가, Key Result는 지표 하나·목표값 하나의 제목과 구체 기준을 갖췄는가, 범위 경계가 분명한가(구분 정본: `task:keyresult` 스킬)
   - 설계 선택: 결정마다 이유와 기각한 대안이 있는가
2. 한 줄로 안내한다: `위 의제로 /grill-me 를 실행해 주세요. 인터뷰가 끝나면 이어서 스펙 확정(Step 2)으로 갑니다.`
   작업이 코드 레포 변경이고 용어집·ADR을 레포에 남기려면 `/grill-with-docs`를 함께 안내한다.
3. 인터뷰가 끝나면(사용자가 합의를 확인하거나 "이어서"라고 하면) 같은 대화에서 Step 2로 간다. 인터뷰 결과(확정된 결정, 남은 미결)는 대화 맥락에서 정리해 Step 2의 입력으로 쓴다.

- 사용자가 "인터뷰 생략"을 명시하면 인터뷰 없이 Step 2로 넘어가 tech-spec 1단계(배경 파악)부터 대화로 채운다(Claude가 스스로 생략하지 않는다).
- 이미 `/grill-me` 인터뷰를 마치고 이 스킬을 부른 경우는 안내하지 않고 Step 2로 간다.

### Step 2: to-tech-spec으로 내용 확정

`to-tech-spec`을 Skill 도구로 호출한다. args에 **eng-note 모드**, 연결할 Task page_id, Step 1 인터뷰 결과를 넘긴다.

- tech-spec은 Step 1 인터뷰 결과를 Step 1 입력으로 쓴다(이미 확정된 내용은 다시 묻지 않는다).
- 문제 검증 게이트(G1~G5, 정본은 `~/.claude/docs/hypothesis-first.md` "문제" 절), 단계마다의 섹션 루프와 lint, codex·Claude 스펙 리뷰("6단계: 검토")를 그대로 거친다.
- tech-spec은 Notion에 쓰지 않는다. 확정된 스펙을 tech-spec Step 7 "eng-note 모드의 매핑"으로 sections 키에 나눠 돌려주고, Notion 저장은 이 스킬의 Step 4가 한다.

### Step 3: sections.json 작성

tech-spec이 돌려준 내용을 sections 키별로 다듬는다. Tech Spec 섹션 → sections 키 대응은 `to-tech-spec` Step 7
"eng-note 모드의 매핑"이 정본이고, 이 표는 키별 작성 기준의 정본이다.

| sections 키 | 작성 기준 |
|-------------|-----------|
| `problem` | 핵심 문제를 현재형으로 쓴다. 특정 해결책이나 도구의 이름과 그 부재로 쓰지 않는다(정본: `~/.claude/docs/hypothesis-first.md` "문제"). Tech Spec을 거쳤으면 문제 정의의 핵심 문제 문장만 옮기고, 수치와 드러나는 방식은 `before`에 둔다. 이 문장이 Task의 `문제`로 그대로 가므로 관측값을 넣지 않는다. 조사 중이면 현상과 영향을 쓴다 |
| `root_cause` | 신호가 아니라 신호를 만든 메커니즘. 측정으로 확정한 원인만 사실로 쓰고, 확인하지 못했으면 `(원인 미확인)` 아래에 원인 후보(둘 이상 + 그 외)와 변별 증거를 적는다 |
| `value` | 개선 후 사람·팀이 얻는 것(1~4 불릿) + `Key Result:` 한 줄 지표 제목 + 구체 기준 하위 불릿, 상태 전환형·조사형이면 대신 `완료 기준:` 체크리스트(`task:keyresult` 스킬). 라벨 형식은 `tasks:capture` "섹션별 작성 기준 > 기대 가치"와 같다. 해결 가설은 넣지 않는다(`design`의 주된 결정 H3에 있다) |
| `before` / `after` | 같은 축으로 대응되게 쓴다(Before의 각 항목에 After가 짝을 이룬다) |
| `changes` | 변경 대상별 As-Is → To-Be. 설정 수준 diff는 코드 블록 |
| `goals` | 아래 "Goals·Key Result·실행 계획 구분" |
| `design`의 `### 검증 설계` | 이 작업이 틀릴 수 있는 지점(전제, 동작, 결과, 부작용)에서만 항목을 뽑고, 항목마다 어떻게(다시 돌릴 수 있는 쿼리·명령), 기준, 언제, `실패하면:`을 쓴다(정본: `~/.claude/docs/hypothesis-first.md` "항목을 뽑는 곳"). 해당하는 지점이 없으면 `해당 없음: 이유`로 둔다. 세부 케이스는 `plan`의 검증 도구 항목에 둔다 |
| `non_goals` | 이번엔 다루지 않는 것(오버엔지니어링 방지 경계), 비가역 변경이면 롤백 시나리오 |
| `design` | tech-spec "설계"의 H3 순서를 따른다: 주제별 H3마다 "어떻게 → 결정 → 해결 가설(주된 결정 H3만) → 왜(근거) → 감수하는 것 → 버린 안 → 다시 볼 신호", 사용자가 고르지 않은 선택은 `(미정: ...)` 그대로, 이어서 `### 검증 설계`(구현의 검증), `### 예상 질문`. 대응 유형 스펙(CVE, EOL, 만료)이면 to-tech-spec "eng-note 모드의 매핑"의 대응 유형 표를 따른다: 대응 방안의 H3, `### 검증 설계`, `### 종료 조건` 순서이고, `before`의 마지막에 `침해 여부:` 불릿을 둔다. tech-spec의 `<details>` 토글(근거와 고민)은 노트 스크립트가 변환하지 않으므로 불릿(R/Q 항목 > 내용)으로 펼친다. 다이어그램(Step 3-1) |
| `plan` | 아래 "실행 계획 작성 기준" |
| `history` | 생성 시점엔 보통 비운다. 이후 `append-content --section "실행 기록"`으로 날짜별 누적 |
| `result` | 완료 후 채운다. 성공 기준 대비 측정값 |

#### Goals·Key Result·실행 계획 구분

`goals`(Goals), `value`의 `Key Result:`(Key Result), `plan`(실행 계획)은 세 칸 구분 기준을 따른다. Goals·Key Result의 정본은 `task:keyresult`, 실행 계획의 정본은 `task:split` 스킬이다(Goals는 큰 방향, Key Result는 한 줄 지표 제목 + 구체 기준 하위 불릿, 실행 계획은 단계 > Task > 하위 항목). sections.json을 쓰기 전에 두 스킬을 읽는다.

#### 실행 계획 작성 기준

- 단계·Task·하위 항목의 단위, 순서, 문체, 완료 조건, KR 표시는 `task:split` 스킬을 따른다.
- 인프라·설정 변경이 있으면 마지막에 `롤백:` 라벨 불릿으로 원복 방법과 소요 시간을 적고, 생략하지 않는다.
  문서·설계만 하는 작업처럼 되돌릴 인프라 변경이 없으면 `롤백:` 라벨째 생략한다("변경 없음, 문서 수정으로 되돌림" 같은
  빈 문장을 쓰지 않는다. 2026-09-27 QA 피드백).
- 계획이 실행 중 바뀌면 이 체크리스트를 고치고,
  왜 바뀌었는지는 `진행 기록`에 남긴다.

#### Step 3-1: 설계 시각화 (가능하면 다이어그램 1개 이상)

`design`에는 가능하면 `archify` 또는 `diagram-design`으로 만든 다이어그램을 넣는다.

- 도구 선택:
  - `archify`: 시스템·인프라 아키텍처, 요청 흐름, 시퀀스, 데이터 흐름, 상태 전이
  - `diagram-design`: 선택지 비교(매트릭스·사분면), 계층·우선순위, 타임라인·전환 순서, 수치 차트, 의사결정 흐름도
- 절차:
  - 해당 스킬로 HTML을 만든 뒤 그 스킬의 PNG 내보내기 절차로 **흰 배경 PNG**를 만든다(Notion 다크 모드 대비). 파일은 스크래치패드에 둔다.
  - `design` 마크다운에 `![캡션](/절대/경로/diagram.png)` 한 줄을 넣는다. 스크립트가 업로드해 이미지 블록으로 넣는다(png·jpg·gif·webp·svg, 20MB 이하).
- 생략 조건:
  - 구조·흐름·비교가 없는 순수 텍스트 결정은 그리지 않는다. 생략했으면 결과 출력에 이유를 한 줄로 적는다.
- 다이어그램은 본문을 대신하지 않는다. 결정에 필요한 핵심은 불릿으로도 남긴다.

### Step 4: 페이지 생성 + Task 동기화

sections JSON은 스크래치패드에 Write한 뒤 넘긴다.

```bash
# 1. 노트 생성 (Task가 있으면 반드시 --task)
python3 /Users/changhwan/.claude/skills/notion:add-engineering-note/scripts/notion-eng-note.py create \
  --title "제목" \
  --group "#업무노트" \
  --task "<task-page-id>" \
  --sections "/path/to/scratchpad/eng-note-sections.json"

# 2. Task의 문제/근본 원인/기대 가치를 노트 최종본으로 교체 (같은 문장을 그대로 넘긴다)
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py update-why \
  --page-id "<task-page-id>" \
  --sections-file "/path/to/scratchpad/task-why.json"   # {"problem": ..., "root_cause": ..., "value": ...}
```

- `--task`를 넘기면 스크립트가 노트의 `Task` relation과 Task의 `Working Note` relation을 양방향으로 건다.
- `update-why`는 Task에 해당 heading이 없으면(구 템플릿 Task) 아무것도 쓰지 않고 실패한다. 이때는 동기화를
  건너뛰고 결과 출력에 "Task 동기화 생략(구 템플릿)"을 적는다.
- 템플릿이 30초 안에 적용되지 않으면 스크립트가 그 페이지를 휴지통으로 보내고 같은 구조로 다시 만든다
  (`template_applied: false`, 전체 너비 등 템플릿 설정만 빠진다).

### Step 5: 결과 출력

```
업무 노트 생성 완료.
- 제목: {title}
- Group: {group}
- Task 연결: {있음(page_id) | 없음}
- Task 동기화: {문제/근본 원인/기대 가치 교체 | 생략(이유)}
- 템플릿: {적용 | 미적용(template_error) → 같은 구조로 대체 생성}
- 인터뷰: {/grill-me 결정 N개, 남은 미결 M개 | 사용자 요청으로 생략}
- 설계 다이어그램: {N개 (도구명) | 생략 (이유)}
- URL: {url}

작업을 마치면 /task:review로 성과 측정, PAR, 성장 회고를 남겨 두세요(개인 Task 본문에 저장됩니다).
```

- 마지막 회고 권장 문구는 생략하지 않는다. 회고는 업무 노트가 아니라 개인 Task 본문에 남긴다.

### Step 6: 검증

- `success`를 확인한다. `false`면 `error`를 그대로 전달한다(`NOTION_TOKEN not set` → `~/.secrets.zsh` 확인).
- `--task`를 넘겼다면 `task_linked`를 확인한다. `false`면 `task_link_error`를 전달한다(노트는 생성됐고 Task 쪽
  역방향 링크만 실패한 상태이므로 page_id 확인 후 재시도하거나 Notion에서 수동 연결).
- `template_applied: false`면 `template_error`를 전달한다(템플릿 ID 변경·권한 문제일 수 있다).

---

## 생성 이후 갱신 (진행 기록 / 작업 결과)

생성 시점에 비워 둔 섹션은 작업이 진행되거나 끝날 때 `append-content --section`으로 해당 섹션 끝에 붙인다.
페이지 끝이 아니라 섹션 안에 들어가므로 템플릿 구조가 유지된다.

```bash
# 진행 기록: 의미 있는 이벤트(배포, 이슈 발견, 방향 전환)마다 날짜를 붙여 짧게
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py append-content \
  --page-id "<노트 page_id>" --section "실행 기록" \
  --content "- 2026-07-07: canary 배포 완료, AnalysisRun 통과"

# 작업 결과
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py append-content \
  --page-id "<노트 page_id>" --section "작업 결과" --content "- ..."
```

- `--section`은 heading 텍스트다. 정확히 일치하는 heading이 없으면 접두어로 찾는다.
- 성과 측정, PAR·이력서 문장, 성장 회고는 업무 노트에 쓰지 않는다. 작업 회고나 완료 때 `task:review`로 쓰고 개인 Task 본문에 남긴다.
- 실행 계획 체크박스를 대신 체크하지 않는다(본문 덮어쓰기 위험). 진행 상황은 진행 기록에 남긴다.

---

## 최근 노트 목록 조회

```bash
python3 /Users/changhwan/.claude/skills/notion:add-engineering-note/scripts/notion-eng-note.py list --limit 10
```
