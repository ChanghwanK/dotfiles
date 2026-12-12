---
name: tasks:capture
description: |
  작업 중 떠오른 아이디어·할 일을 Notion Task DB에 즉시 캡처하는 스킬. Task 템플릿을 기본 적용하고 세션 맥락으로 섹션을 채운다("pass"/"simple"이면 제목만).
  사용 시점: 떠오른 아이디어 기록, 나중에 할 일 메모, 백로그 적재, 당장 노트를 쓰지 않을 작업의 맥락 보존.
  트리거 키워드: "캡처", "capture", "나중에 할 일", "아이디어", "메모해 둬", "할 일 메모", "잊기 전에",
  "Task 추가", "새 Task", "할 일 추가", "Task 만들어줘", "태스크 추가", "/tasks:capture".
model: sonnet
allowed-tools:
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py create-task *)
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py link-related-task *)
  - AskUserQuestion
  - Write
---

# tasks:capture

Notion Task DB에 Task를 만든다. 나중에 연 사람이 무슨 작업이고 무엇이 문제이고 왜 하려 했는지, 어디서부터 이어 가면 되는지를
알 수 있어야 한다. 작업의 맥락은 `작업 Context`가 보존한다.

## 핵심 원칙

- **템플릿이 기본**: 모든 캡처는 Task 템플릿으로 만들고 섹션을 채운다
- **pass/simple일 때만 생략**: 입력에 "pass" 또는 "simple"(대소문자 무관)이 있을 때만 제목(+due)만으로 만든다(Step 2-B).
  "가벼워 보인다"는 이유로 Claude가 스스로 생략하지 않는다
- **light일 때는 조사를 미룬다**: 입력에 "light", "경량", "가볍게"가 있을 때만 경량 경로(Step 1.5-L)로 간다. 템플릿은 적용하고, 세션에서 이미 확인한 것만 쓰며, 추가 측정과 질문은 하지 않고 다음 조회로 남긴다. 이 경로도 Claude가 스스로 고르지 않는다
- **추정으로 채우지 않는다**: 세션에서 확인되지 않은 내용은 비워 두거나 `(미확인)`으로 쓴다
- **확인은 1회**: 섹션 초안과 속성(Due/Type)을 한 화면에 모아 한 번에 확인받는다
- 출력은 완료 메시지와 제목 링크뿐이다

## 입력 파싱

| 속성 | 추출 방법 | 기본값 |
|------|-----------|--------|
| **이름** (필수) | 아래 "제목" 규칙으로 Claude가 합성 | 없음 |
| **Category** | "개인", "MY", "personal", "사적" → MY, 그 외 WORK | `WORK` |
| **Due Date** | YYYY-MM-DD 또는 "오늘"/"내일"/"이번 주 금요일"/"다음 주" → KST 절대 날짜 | 누락(아래 추천 로직) |
| **Description** | 아래 "Description" 규칙 | 템플릿 경로에서는 반드시 작성 |
| **Images** | 파일 경로, URL, 대화에 첨부된 이미지 | 없음 |
| **Type** | "Task"/"Project" 명시 또는 문맥상 명확("여러 단계로", "설계+구현+배포"). 명시가 없으면 확인 화면에 `Type: Task [추천]` | `Task` |
| **simple 여부** | "pass"/"simple" 명시 여부 | 아니오 |

**이미지**: 경로·URL마다 `--image`를 붙인다. 대화에 시각 첨부된 이미지는 `~/.claude/todo-images/<title-slug>.png`로 저장해 경로를 쓴다.
URL은 이미지 블록, 로컬 경로는 callout 텍스트로 페이지 끝(작업 Context 뒤)에 붙는다.

**제목**: 입력 전체를 제목으로 쓰지 않는다.
- 짧은 입력: 메타 키워드("개인", "pass", "simple" 등)만 지운다
- 조건·이유·배경이 붙은 입력: 동사+목적어를 담은 20~40자로 합성하고 조건·이유는 뺀다. `[카테고리 태그]`는 앞에 유지한다
- `#Task - ` / `#Project - ` 접두어는 `create-task`가 Type에 따라 붙이므로 `--name`에는 빼고 넘긴다. 확인 화면과 완료 보고는 접두어가 붙은 최종 제목(응답 JSON의 `name`)으로 보인다

**Description**:
- 템플릿 경로: 어떤 작업인지 한 줄(대상 + 무엇을 하는가). 문제·이유는 본문 섹션에 쓰고 반복하지 않는다
- simple 경로: 제목 외 추가 정보(조건·이유·배경)가 있을 때만 원문을 요약한다

예시와 엣지 케이스: `references/extraction-rules.md`

### Due Date 추천 (파싱되지 않았을 때)

| 입력 신호 | 추천 |
|-----------|------|
| "긴급", "프로덕션", "장애", "OOM", "크리티컬" 등 | 이번 주 금요일 |
| 업무 키워드 + 구체 액션(분석, 구현, 배포, 검토 등) | 다음 주 금요일 |
| 기본(아이디어/메모), "나중에", "언젠가", "시간 되면", "여유 될 때" | 없음 |

## 본문 섹션 (Task 템플릿)

템플릿 구조의 단일 출처는 Notion 템플릿(`notion-task.py`의 `TASK_TEMPLATE_ID`)이다. 스크립트가 템플릿을 적용하고 heading 아래를 채우며,
Claude는 sections JSON만 만든다. 값은 Markdown이고, 생략한 키는 템플릿의 빈 칸으로 남는다.

키 → heading: `problem` → `### 문제`, `root_cause` → `### 근본 원인`, `value` → `### 기대 가치`(세 H3는 `## 왜 이걸 해야하는가?` 아래),
`context` → `## 작업 Context`. 예: `{"problem": "- ...", "value": "- ...\n\nKey Result:\n\n- KR1: ...", "context": "출발점:\n\n- ...\n\n해결 가설:\n\n- ...\n\n다음 액션:\n\n- ..."}`

### 섹션별 작성 기준

- **문제**: 관측된 사건이 아니라 그 사건을 가능하게 한 핵심 문제를 현재형으로 쓴다(정본: `~/workspace/agent-plugins/cstack/skills/principle-problem-statement/SKILL.md`, Task에서 쓰는 범위는 아래 "현상을 빼고 문제를 쓴다").
  신규 구축·학습·개인 일은 "지금 없어서 불편한 것 / 막혀 있는 것"을 한두 줄로 쓴다
- **근본 원인**: 신호가 아니라 신호를 만든 메커니즘. 측정으로 확정한 원인만 사실로 쓰고, 아니면 `(원인 미확인)` 아래에 세션에서 논의한 만큼
  원인 후보와 변별 증거를 적는다(`~/workspace/agent-plugins/cstack/skills/principle-problem-statement/SKILL.md` "원인 가설"). 원인 개념이 없는 작업(신규 구축, 학습, 개인 일)은 키를 생략한다
- **기대 가치**: 끝나면 사람·팀이 무엇을 얻는가를 1~4 불릿으로 쓴다. 해결할 문제가 정해졌으면 아래 라벨을 붙인다
  - 해결 가설은 여기에 쓰지 않는다. 기대 가치는 무엇을 이루면 끝났는지만 정하고, 해결책을 함께 적으면 Key Result가 그 해결책의 성공을 재는 쪽으로 끌려간다. 해결 가설은 `작업 Context`의 `해결 가설:`에 둔다
  - `Key Result:` 한 줄 지표 제목(지표 하나·목표값 하나) + 구체 기준 하위 불릿. 형식은 `task:keyresult` 스킬 "Key Result"가 정본이다.
    현재값만 알면 `현재값 → (목표 미정)`
  - 상태 전환형·조사형 작업은 `Key Result:` 대신 `완료 기준:` 체크리스트를 쓴다. 고르는 기준과 형식은 `task:keyresult` "Key Result를 쓸지 정하기"
  - 정의 전 캡처, 학습·개인 일처럼 해결할 문제가 없으면 라벨을 생략한다. Goals와 실행 계획은 Task가 아니라 Tech Spec에서 다룬다(세 칸 구분은 `task:keyresult`)
- **작업 Context**: 이 세션을 못 본 사람이 재조사 없이 다음 액션을 시작할 수 있어야 한다. 세션에 근거가 있는 라벨만 쓴다
  - `출발점:` 어떤 알럿·대화·세션·요청에서 나왔는가(날짜 포함)
  - `확인한 사실:` 측정치·관측값과 그 값을 다시 얻는 방법(쿼리, 명령, 대시보드 이름). 시각·횟수·지속 시간·재발 이력은 문제가 아니라 여기에 둔다
  - `관련 리소스:` PR URL, 파일 경로, Grafana·Notion 링크
  - `해결 가설:` 세션에서 해결 방법을 이미 골랐을 때만, 한 줄 `무엇을 하면 → 어떤 동작 때문에 → 어떤 결과`. 결과는 기대 가치의 Key Result 말로 쓴다. 아직 고르지 않았으면 쓰지 않고 후보는 `검토한 것:`에 둔다
  - `검토한 것:` 세운 가설과 기각한 대안, 기각 근거(실제로 논의했을 때만)
  - `다음 액션:` 재개 시 첫 행동 하나
  - `미결 질문:` 아직 답이 없는 것

### 정의되지 않은 불편함에서 시작한 작업

신호: 입력이 불편함을 형용사로 말하고("코드가 복잡하다", "재사용이 어렵다") 제목이 해결책 이름(모듈화, 리팩터링, 표준화, 마이그레이션)이며,
무엇이 어떤 순간에 걸렸는지(구체 사례)가 입력과 세션에 없다. 문제를 지어내지 않고 `/grill-me` 인터뷰로 넘길 수 있게 쓴다.

- 문제: `- (정의 전) {사용자가 말한 불편함 요지}` 한 줄. 현상 제거·추상화 판별은 적용하지 않는다
- 근본 원인: 키 생략
- 기대 가치: 사용자가 말한 동기를 사용자 표현에 가깝게
- `출발점:`: "정의되지 않은 불편함에서 시작"과 사용자가 한 말 그대로
- Step 1.5-B에서 문제 정의를 요구하지 않는다. 동기가 없을 때만 "이걸 왜 하고 싶으세요?"를 Due 질문과 묶어 묻는다

### 현상을 빼고 문제를 쓴다

문제 쓰는 법의 정본은 `~/workspace/agent-plugins/cstack/skills/principle-problem-statement/SKILL.md`이다(원칙, 구성 요소, "현상과 문제 가르기", "문제 점검 질문"). Task에서는 그중 아래만 쓴다.

- `문제`에는 핵심 문제를 쓴다. 특정 해결책이나 도구의 이름과 그 부재("X가 없다")로 쓰지 않는다(표준, 기준, 담당의 부재는 쓸 수 있다. 정본 "원칙")
- 정본 "원칙"을 `문제`의 문장마다 적용한다
- 해결 대상(특정 파일·문서·도구·리소스 이름)은 근본 원인이나 근거로 내린다(예: "README 기준이 `aws_rds_cluster`를 제외한다" → "조직의 결정이 리소스 종류마다 따로 정의되어, 같은 결정이 종류에 따라 다르게 적용된다")
- 지운 관측값(현상과 영향)은 `확인한 사실:`로 옮긴다. 같은 사실을 두 섹션에 쓰지 않는다
- 진짜 문제 좁히기, 핵심 관계, 함께 다룰 문제는 Task에 쓰지 않는다. 필요하면 Tech Spec에서 다룬다

### 문장·포맷

- 초안 시점부터 `~/workspace/agent-plugins/cstack/docs/notion-writing-style.md` "쓰기 시점 체크리스트"를 적용한다
- 체크리스트는 `- [ ] 항목`으로 쓴다(스크립트가 to_do 블록으로 변환). 목차 텍스트는 쓰지 않는다(템플릿의 목차 블록이 만든다)

## 워크플로우

### Step 1: 입력 파싱

"입력 파싱" 규칙으로 속성을 뽑는다(내부 처리). "pass"/"simple"이 있으면 Step 2-B, "light"/"경량"/"가볍게"가 있으면 Step 1.5-L, 아니면 Step 1.5로 간다.

### Step 1.5: 세션 컨텍스트 분석 게이트 (템플릿 경로)

1.5-A → 1.5-B 순서로 통과시킨다(경량 경로는 1.5-L만). 순서가 반대면 "정보는 많은데 전부 증상"인 경우를 걸러내지 못한다.

#### grill-me 인터뷰 결과가 있는 경우 (먼저 확인)

args에 "grill-me 인터뷰 완료"가 있거나 세션에서 `/grill-me` 인터뷰가 끝났으면 그 결과를 1차 입력으로 쓴다.
- 확정된 문제·목적·근거로 섹션을 합성하고 1.5-B 질문은 하지 않는다
- 인터뷰로 문제가 정의됐으면 `(정의 전)`을 쓰지 않는다
- 남은 Gap은 `미결 질문:`, 확정된 결정은 `검토한 것:`으로 옮긴다
- 정본 "원칙"은 합성한 `문제` 문장에 그대로 적용한다

#### Step 1.5-A: 진짜 문제 검증

`~/workspace/agent-plugins/cstack/skills/principle-problem-statement/SKILL.md`의 "문제 검증 게이트"(G1~G5)를 초안 전에 자문하고, 걸리면 사용자에게 묻기 전에 조회·측정으로 해소한다. 게이트의 정본은 그 원칙이고 여기에 다시 적지 않는다. Task에서 달라지는 것만 아래에 둔다.

- 알럿·인시던트에서 파생된 Task는 G1·G2를 건너뛸 수 없다(근본 원인은 알럿 아래의 메커니즘에, 여파는 같은 메커니즘이 건드린 옆 대상에 있다)
- G3의 대상은 `확인한 사실:`의 근거다
- 게이트 뒤에 정본 "원칙"으로 `문제` 문장을 본다. 걸린 관측값은 작업 Context로 옮긴다
- 선행 RCA verdict가 `MISMEASURED`면 문제·근본 원인을 메커니즘이 만든 비용으로 쓰고, `NO IMPACT (NOISE)`면 근본 해결 Task가 아니라 알럿 룰 튜닝 Task다

#### Step 1.5-L: 경량 경로 (light/경량/가볍게 명시 시만)

확인된 맥락을 잃지 않으면서 조사를 뒤로 미루는 경로다. 정본의 "줄여 쓰는 경우 > 작은 작업"에 해당한다.

- 세션에서 이미 확인한 것만으로 섹션을 쓴다. 새 조회·측정을 하지 않고, 1.5-B의 질문도 하지 않는다(Due 누락만 1회 묻는다)
- 게이트는 문장만 보는 G1, G2, G5와 "원칙"만 적용한다. G3, G4(재측정, 표본 넓히기)는 하지 않는다
- 핵심 문제를 쓸 근거가 없으면 `문제`에 현상과 영향을 쓰고, `근본 원인`은 `(원인 미확인)`으로 둔다
- 하지 않은 확인은 `미결 질문:`에, 재개할 때 처음 할 조회는 `다음 액션:`에 쓴다
- 확인은 Step 2-A와 같은 형식으로 받는다

#### Step 1.5-B: 정보 충분성 확인

| 섹션 | 충분 | 불충분 |
|------|------|--------|
| 문제 | 무엇이 안 되거나 부족한지가 대화에 구체적으로 있음 | "이거 해줘" 수준 |
| 기대 가치 | 영향, 불편함, 얻는 것이 명시됨 | 동기 언급 없음 |

불충분하고 조회로도 해소되지 않으면 등록 전에 AskUserQuestion으로 묻는다(가벼운 작업도 예외 없음). Due 누락이면 같은 질문에 묶어 1회만 묻는다.

```
Task를 만들기 전에 확인할게요.
1. 문제: 지금 무엇이 안 되거나 부족한가요?
2. 이유: 이걸 하면 무엇을 얻나요? 안 하면 어떤 영향이 있나요?
3. (Due 누락 시) 마감일: 추천 {날짜} / 다음 주 금요일 / 없음
```

근본 원인과 작업 Context는 묻지 않는다. 근거가 없으면 근본 원인은 생략하거나 `(미확인)`, 작업 Context는 `출발점:`과 `다음 액션:`만이라도 쓴다.

### Step 2: 확인

#### Step 2-A: 템플릿 경로

Description + 섹션 초안(채운 섹션 전부) + 속성을 한 번에 보이고 확인받는다. Due를 추천값으로 채웠으면 고른 신호를 한 줄로 적는다.

```
다음 내용으로 Task를 생성할까요? (Type: Task [추천] · ~{due})
제목: #Task - {이름}
Description: {한 줄}

{섹션 초안: ### 문제 / ### 근본 원인 / ### 기대 가치(Key Result:) / ## 작업 Context(해결 가설:)}

1. 생성 [추천]
2. 수정 (속성·본문 직접 입력)
0. 취소
```

- "1. 생성" → Step 3
- "2. 수정" 또는 자유 문장의 수정 요청 → 반영한 뒤 바뀐 섹션만 다시 보이고 같은 3지선다로 재확인한다. 수정 요청은 생성 승인이 아니다
- "0. 취소" → 중단

#### Step 2-B: simple 경로 (pass/simple 명시 시만)

섹션 합성과 게이트를 건너뛴다. Due가 파싱됐으면 바로 Step 3. 누락이면 1회 묻는다:
`1. 이번 주 금요일 ({날짜}) [추천]` / `2. 다음 주 금요일 ({날짜})` / `3. 마감일 없음` / `4. 직접 입력 (예: 내일)` / `0. 취소`.
직접 입력 파싱에 실패하면 마감일 없음으로 두고 완료 메시지에 경고로 표시한다.

### Step 3: Notion Task 생성

sections JSON은 셸 인용이 깨지기 쉬우므로 스크래치패드에 Write하고 `--sections-file`로 넘긴다.

```bash
# 템플릿 경로 (기본). 이미지가 있으면 --image "<URL 또는 경로>"를 반복해 붙인다
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py \
  create-task --name "Task 이름" --due "2026-03-27" \
  --category "WORK" --type "Task" --description "어떤 작업인지 한 줄" \
  --sections-file "/path/to/scratchpad/task-sections.json"

# simple 경로 (pass/simple 명시 시만)
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py \
  create-task --name "Task 이름" --category "WORK" --simple
```

템플릿 적용이 30초 안에 안 되거나 채우기가 실패하면 스크립트가 같은 heading 구조로 다시 만들고(버튼만 빠짐)
`template_applied: false`, `template_error`를 돌려준다. `--body`/`--body-file`은 쓰지 않는다(deprecated).

### Step 3.5: Task 간 연결 / PR 참조

후속·연관 Task는 본문 텍스트 백링크가 아니라 `Related Task` self-relation(양방향 sync)으로 연결한다.

```bash
# 생성 시 연결
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py \
  create-task --name "Task 이름" --category "WORK" --related-task "<기존-task-page-id>"
# 기존 두 Task를 사후 연결
python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py \
  link-related-task --page-id "<task-A-page-id>" --related-page-id "<task-B-page-id>"
```

PR은 `PR #1234` 텍스트 대신 실제 URL(`https://github.com/riiid/kubernetes/pull/1234`)을 붙인다(Notion이 멘션으로 렌더링).

### Step 4: 완료 출력

JSON의 `success`로 판단한다.

**성공**: 첫 줄 `캡처 완료`에 Due가 있으면 ` (~{due})`, 경고가 있으면 ` (경고: {사유})`를 붙이고, 다음 줄에 `제목: [{name}]({url})`을 반드시 쓴다
(URL을 따로 노출하지 않는다).

```
캡처 완료 (~2026-03-20)
제목: [#Task - Task 이름](https://www.notion.so/xxxxxxxx)
```

- 경고 사유: 직접 입력 파싱 실패(→ 마감일 없음), 또는 simple 경로가 아닌데 `template_applied: false`(`템플릿 미적용: {template_error} → 같은 구조로 대체 생성, 버튼 없음`)

**실패**: `error`를 사람이 읽을 말로 옮긴다. 예: `캡처 실패: NOTION_TOKEN 미설정. 1Password에서 토큰을 확인하세요.`

## 범위

- 이 스킬은 Task 생성만 한다. 상태 변경은 `notion-task.py update-status`, 이월은 `notion-task.py carry-over`, 삭제는 Notion에서 직접 한다
- 같은 이름 Task가 있어도 중복 생성한다(의도된 설계)
