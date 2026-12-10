---
name: tasks:tech-spec
description: |
  인프라/DevOps·트러블슈팅·기능 개발 Tech Spec을 사용자와 함께 쓰는 스킬. 배경 파악 → 문제 정의 → Objective와 Goals·KR → 해결 방법 찾기
  (research:deep 자율 실행 후 후보 비교, 사용자가 선택) → 설계·구현 작성 → 검토의 6단계를 사용자가 "넘어가자"고 할 때마다 진행한다.
  섹션마다 초안을 보이고 약한 곳을 짚어 반복해 다듬으며, 리서치와 고민은 근거와 고민 토글로 남기고, 사용자가 원할 때마다 codex·Claude 리뷰를
  돌린다. 결과는 HTML Artifact로 낸다(Notion에는 쓰지 않는다. 옮기는 것은 사용자).
  사용 시점: (1) 인프라 변경 계획 수립, (2) 설계 의사결정 구조화, (3) 트러블슈팅 조사와 해결 설계, (4) 대화 내용을 스펙으로 정리,
  (5) notion:add-engineering-note가 /grill-me 인터뷰 뒤 호출(eng-note 모드).
  트리거 키워드: "tech spec", "테크 스펙", "기술 스펙", "스펙 문서", "tech-spec 작성", "/tasks:tech-spec".
allowed-tools:
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:tech-spec/scripts/spec_tool.py *)
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:tech-spec/scripts/codex_review.py *)
  - Bash(cp *)
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py read-page *)
  - Skill
  - Agent
  - Artifact
  - Read
  - Write
  - Edit
---

# tasks:tech-spec: Tech Spec 스킬

```
1 배경 파악 → 2 문제 정의 → 3 Objective와 Goals·KR → 4 해결 방법 찾기 → 5 설계·구현 작성 → 6 검토
각 단계 안: 섹션 루프(초안 → 약한 곳 1~3개 → 사용자 의견 → 반영 → lint → render → 같은 URL로 재게시)
단계 전환: 사용자가 "넘어가자"고 할 때만
```

`S=/Users/changhwan/.claude/skills/tasks:tech-spec/scripts/spec_tool.py`
`C=/Users/changhwan/.claude/skills/tasks:tech-spec/scripts/codex_review.py`
`SK=/Users/changhwan/.claude/skills/tasks:tech-spec`

## 핵심 원칙

- **작성법 정본은 `assets/spec-format.md`다.** H2 일곱 개와 Objective 콜아웃만 고정이고 H3는 유형별 "다룰 내용"에서 이 작업에 맞는 것만
  골라 짓는다. 다이어그램 규칙, 트러블슈팅 단계별 필수 항목도 거기 있다. 시작할 때 반드시 Read한다
- **품질은 반복으로 만든다.** 한 번에 잘 쓰려 하지 않는다. 섹션마다 spec-format "다듬을 때 보는 질문"으로 약한 곳을 짚고 사용자와 고친다.
  `lint`는 렌더 전에 깨지는 것(토글 순서·짝, em dash, 목록 들여쓰기)만 본다. 품질의 합격 판정 도구가 아니다
- **결정은 사용자가 한다. Claude는 비교와 추천까지만.** 선택 지점에서는 옵션별 장단점, 트레이드오프, 추천을 보여 주고 사용자가 고른 것만 본문에 확정으로 쓴다.
  고른 선택지는 고민 Q 항목에 `(채택: 사용자 선택, 날짜)`로 표시한다. Claude가 추천만 한 것은 `(미정)`이다(핵심이면 H3 제목,
  일부면 `(미정: 누가, 무엇을 보고, 그때까지의 추천)`). 리뷰를 반영해 선택이 바뀌면 사용자에게 확인받기 전까지 `(미정)`이다
- **문서 하나가 SSOT다.** 결론은 본문, 리서치·고민은 관련 H3 아래 "근거와 고민" 토글, 학습·구현 중 이슈는 작업 기록. 토글을 열지 않아도
  본문만으로 설계가 읽혀야 한다
- **근거는 출처, 확인한 버전, 적용 조건을 기록한 것만 쓴다.** research:deep 결과든 직접 확인한 공식 문서든 같다. 사내 사실은 조회한
  측정·파일만 근거다. 원인을 측정하지 못했으면 `(원인 미확인)`
- **리뷰 지적은 하나도 흘리지 않고, 수용도 검증한다.** 6단계 "판정과 반영"을 따른다
- **산출물은 실행 폴더에 남긴다.** `~/.claude/tech-spec-runs/<날짜>-<slug>/`: `spec.md`, `spec.html`, `history/`, `reviews/`,
  `adjudication.md`, `run.json`, 있으면 `context/`, `research/`(링크). 지우지 않는다
- 문서 본문 문체는 `~/.claude/docs/notion-writing-style.md`. Notion에는 쓰지 않는다(Notion MCP 쓰기 도구를 부르지 않는다)

## 모드

| 조건 | 모드 | 차이 |
|------|------|------|
| `/tasks:tech-spec`, "테크 스펙 써줘" | **함께 쓰기** | 아래 6단계 |
| notion:add-engineering-note에서 호출 | **eng-note** | `/grill-me` 인터뷰 결과를 1~3단계 입력으로 쓰고(다시 묻지 않는다, 빈 곳만 확인), 마무리에서 Notion 매핑을 호출한 스킬로 돌려준다 |

## 진행 규칙

**단계 전환**: 각 단계는 사용자가 "넘어가자"(또는 같은 뜻)라고 해야 다음으로 간다. Claude가 먼저 넘어가지 않는다. 앞 단계로 돌아가자고 하면
돌아간다. 단계를 마칠 때 "이 단계에서 정한 것" 2~3줄과 다음 단계 한 줄을 보이고 기다린다.

**섹션 루프** (2~5단계에서 섹션이나 H3 하나마다)
1. 초안을 `spec.md`에 쓰고 채팅에는 그 부분만 짧게 보인다
2. spec-format "다듬을 때 보는 질문"으로 약한 곳을 **1~3개만** 짚는다. 설계 판단에 영향이 큰 것부터, 각 지적에 "지금 문장 → 고친 예"
3. 사용자 의견을 듣고 반영한다. 사용자가 다르게 보면 사용자 판단을 따른다
4. 출력한다(아래 "출력")

**출력** (섹션 루프마다, 검토 반영 뒤마다)
1. 깨짐을 확인한다. `ok: false`면 그 줄만 고친다
   ```bash
   python3 $S lint {run_dir}
   ```
2. 렌더한다. HTML은 이 명령만 만든다(손으로 쓰거나 고치지 않는다). `--round`를 생략하면 run.json의 마지막 리뷰 라운드를 쓴다.
   `structure.warnings`는 템플릿이나 렌더 코드 고장 신호다. 있으면 사용자에게 한 줄로 알린다
   ```bash
   python3 $S render {run_dir}
   ```
3. 같은 경로로 다시 게시해 같은 URL을 유지한다
   ```bash
   cp {run_dir}/spec.html <scratchpad>/<slug>-tech-spec.html
   ```
   - 세션에서 처음 게시하기 전에 `artifact-design` 스킬을 한 번 로드한다. 템플릿 `assets/spec.html.tmpl`이 디자인을 정하므로 새로 디자인하지 않는다
   - 첫 게시: `Artifact(file_path=<위 경로>, icon="document", description="<Objective 한 문장>")`. 이후: 같은 `file_path`, icon 생략
   - 첫 게시에서 받은 URL을 `run.json`의 `artifact_url`에 Edit로 기록한다
4. 채팅에는 링크 한 줄과 바뀐 부분만 쓴다. 스펙 전문은 마무리 보고에서 한 번만 붙인다

## 1단계: 배경 파악

1. 대화에서 주제, 대상(sphere/circle/env, 서비스 목록), 산출물 종류(설계만 / 구현 / 적용), 이미 확정된 결정을 뽑는다.
   범위가 모호해 **조사 방향이 갈리는 경우에만** AskUserQuestion으로 묻는다
2. 유형을 정한다: 원인을 모르면 트러블슈팅(H1 아래 `단계:` 줄), 앱의 프론트·백엔드·API를 만들거나 고치면 기능 개발, 그 외 인프라.
   `$SK/assets/spec-format.md`를 Read한다
3. 제목(H1)과 slug를 정하고 실행 폴더를 만든다. 연결된 Task가 있으면 Task 제목과 대응되게 짓는다
   ```bash
   python3 $S init <slug> --title "<제목>"            # 출력 경로가 {run_dir}
   ```
   같은 날짜·slug 폴더가 있으면 init이 거부한다. 같은 작업이면 그 폴더로 재개하고(`spec.md`, `adjudication.md`, `run.json`을 읽는다),
   다른 작업이면 slug를 바꾼다
4. 사내 조사: 코드, 설정, 메트릭 중 **이 작업에 필요한 것만** 확인한다. 몇 번의 조회로 끝나면 직접 하고, 넓으면 아래 Agent 중 필요한
   것만 골라 한 메시지에서 동시에 `run_in_background=true`로 띄운다. agent 파일을 Read해 placeholder를 치환하고, 프롬프트 끝에
   "결과를 `{run_dir}/context/<A|B|C|D>-<주제>.md`에 Write하고, 모든 사실에 조회 명령·쿼리·파일 경로를 붙여라"를 덧붙인다

   | Agent | 쓰는 조건 | 파일 |
   |-------|----------|------|
   | A: 클러스터 현재 상태 | sphere/circle이 특정되고 현재 Pod/Deployment 상태를 모를 때 | `$SK/agents/agent-cluster-status.md` |
   | B: 메트릭 현황 | 에러율, 지연, 리소스, 커넥션 수, 비용 수치가 필요할 때 | `$SK/agents/agent-metrics-check.md` |
   | C: 코드베이스 탐색 | values.yaml, 차트 버전, 앱 설정(드라이버·풀)을 확인해야 할 때 | `$SK/agents/agent-codebase-explore.md` |
   | D: 팀 표준 초기 검증 | 신규 리소스·Managed Service 도입, 네트워크 경로(cross-zone·NAT) 변경, dev/stg 스펙 변경 가능성이 있을 때 | `$SK/agents/agent-standard-validation.md` |

   - kubernetes 레포에서 작업 중이면 `devops-wiki/INDEX.md`에서 관련 guardrail·issue 문서를 찾아 읽는다
   - 대화에 이미 조회로 확보한 수치가 있으면 다시 조회하지 않고 출처와 함께 쓴다. 이번 세션에서 Claude가 쓴 요약 문장은 측정이 아니다
5. 확인한 것으로 Background의 `**현재 상태**` 초안을 쓰고, 사용자와 대화로 맞는지 확인한다(섹션 루프)

## 2단계: 문제 정의

`## 문제 정의` 섹션을 섹션 루프로 쓴다. 문제 쓰는 법의 정본은 `~/.claude/docs/hypothesis-first.md` "문제" 절이고, Tech Spec에서의 배치와 유형·크기별로 쓰는 항목은 spec-format "문제 정의"가 정한다.

1. 현상과 영향을 먼저 쓴다(Background에서 사건을 가져오고, 영향은 대상 단위로 센다)
2. 왜 사슬을 사용자와 함께 내려간다. 갈림길에서는 원인 가설과 가르는 관측을 정하고, **가르는 관측은 그 자리에서 조회·측정한다**.
   측정 결과에 따라 문제가 달라지면 측정 전에 본질을 쓰지 않는다
3. 본질 초안을 쓰고 spec-format "다듬을 때 보는 질문"의 문제 정의 질문으로 읽는다. 해결책 이름이나 "~가 없다"가 들어 있으면
   한 단계 되돌아가 다시 쓴다. 사용자가 이미 해결책을 정해 왔어도(예: "PgBouncer 도입") 본질은 해결책 없이 쓴다
4. 단순화한 모델, 부차 문제, 문제가 아닌 것을 쓴다. 걷어 낼 변수는 사용자에게 보이고 동의를 받는다.
   갈래가 여럿이면 기여 크기를 재서 큰 순서로 세우고, 모델이 관측과 맞지 않으면 가정으로 맞추지 않고 가를 조회를 먼저 한다
5. 트러블슈팅 조사 중이면 현상과 영향만 쓰고 본질은 `(원인 미확인)`으로 둔 채 3단계로 넘어간다(원인 규명이 Goal).
   가설 표는 5단계에서 설계의 원인 분석에 쓰고, 원인이 확정되면 여기로 돌아와 본질부터 채운다

쓰고 나서 아래 게이트로 검사하고, 걸리면 사용자에게 묻기 전에 조회·측정으로 먼저 해소한다.
kubernetes 레포에서는 `devops-wiki/03-guardrails/rca-shared-criteria.md` §1이 정본이고 아래는 축약본이다.

| # | 자문 | 걸리면 할 일 |
|---|------|-------------|
| G1 | 알럿·에러 로그·대시보드 이상에서 출발했는가? | 신호가 아니라 신호를 만든 메커니즘을 문제로 쓴다 |
| G2 | 영향을 진단 도구 단위(알럿 횟수, 노드 수, 로그 라인)로 셌는가? | 영향받는 대상(요청, 파드, 서비스, 사용자) 단위로 다시 센다 |
| G3 | 근거가 이번 세션의 내 요약 문장인가? | 재측정한다. "영향 없음" 같은 부정 결론은 그 0을 만든 쿼리를 다시 돌린다 |
| G4 | 표본이 n=1인가? | 창을 7일 이상(30일 권장)으로 넓혀 다시 센다 |
| G5 | 문제 문장에 "와/과, 그리고, ~하고, 또는, 동시에"가 있는가? | 문장을 둘로 나눠 본다. 하나만 풀어도 Objective가 성립하면 나머지는 부차 문제로 내리고 이유를 한 줄 남긴다. 나눌 수 없는 하나의 관계("할당과 수요의 차이")면 그대로 둔다 |


## 3단계: Objective와 Goals·KR

Objective 콜아웃 한 문장, `**가설**` 한 줄, Goal, 그리고 유형에 맞는 판정 칸을 섹션 루프로 쓴다(형식은 spec-format "Goals & KeyResult").
Objective 문장과 Goal 불릿 하나하나에도 G5를 적용한다. 불릿 하나에 목표가 둘이면 그 불릿의 KR·검증이 갈라지므로 불릿을 나눈다(Goal 1~3개 상한은 spec-format을 따른다).

| 유형 | 판정 칸 |
|------|---------|
| 인프라 | KR. 상태 전환형이면 완료 기준을 대신 쓰거나 함께 쓴다 |
| 트러블슈팅 | KR과 함께 완료 기준(조사 단계는 "원인과 인과 근거를 설명할 수 있다 / 해결 방향이 정해진다") |
| 기능 개발 | 완료 기준(QA 시나리오 통과). 문제 지표가 있으면 KR도 |

KR이 수단의 사용률이면 문제 지표로 바꾸자고 제안한다(수단의 사용률은 구현의 완료 기준으로).

## 4단계: 해결 방법 찾기

1. 찾을 것을 사용자와 정한다: 해결 후보, 그 근거, 유사 사례. 질문은 spec-format "리서치 R"의 질문 만드는 법으로 쓴다
2. `research:deep`을 Skill 도구로 호출하고 **자기 절차 끝까지 자율로 돌게 둔다**(중간에 개입하지 않는다). args에는 설계 결정을 가르는 질문을
   쓴다(예: "PgBouncer를 Python 백엔드와 Aurora PostgreSQL 사이에 둘 때: pool_mode별 트랜잭션·prepared statement 의미, HA 배치,
   failover 시 동작, RDS Proxy와의 비교, 운영 사례"). 끝나면 실행 폴더를 연결한다
   ```bash
   python3 $S link-research {run_dir} ~/.claude/research-runs/<날짜>-<slug>
   ```
3. 결과로 후보별 장단점 표, 트레이드오프(무엇을 얻으면 무엇을 잃나), 추천과 이유를 채팅에 보이고 **사용자가 고르게 한다**. 기존 방식 유지·정리안도 후보에 넣는다
4. 고른 결과를 설계의 접근 방식 H3로 쓰고, 후보 비교와 리서치 결론은 그 아래 근거와 고민 토글에 R·Q 항목으로 남긴다
   (고른 것은 `(채택: 사용자 선택, 날짜)`, 버린 것은 `~~후보~~ 기각 (날짜): 이유`). 사용자가 아직 못 고르면 H3 제목에 `(미정)`
- 작은 질문(한 동작, 기본값 하나)은 research:deep 대신 `research` 스킬이나 공식 문서를 직접 확인한다. 어느 쪽이든 R 항목에 출처, 확인한 버전,
  적용 조건을 쓴다
- research:deep이 실패하면 `research` 스킬로 대신하고 사용자에게 한 줄로 알린다

## 5단계: 설계·구현 작성

1. spec-format의 유형별 "다룰 내용"에서 이 작업에 해당하는 것만 고른 H3 목록을 먼저 보이고 동의를 받는다
2. 설계의 H3마다 섹션 루프를 돈다. 본문은 "어떻게 → 옵션별 장단점 → 트레이드오프 → 결정·왜 → 감수하는 것 → 다시 볼 신호"
   (spec-format "주제별 H3 쓰는 법")
   - 선택 지점에서 **멈춘다.** 옵션별 장단점과 트레이드오프, 추천과 이유를 보이고 사용자가 고르게 한다. 고른 뒤에 결정·왜를 쓴다
   - 고르는 데 필요한 사실이 없으면 그 질문만 확인한다(4단계의 작은 질문 방식, 사내 사실은 1단계 방식)
   - 사용자가 지금 못 고르면 `(미정)`과 판단 기준을 쓰고 넘어간다
3. 구현은 설계/구현 경계에 맞춰 어디에 어떤 순서로 만드는지 쓴다. 코드 레벨이 필요하면 실제 저장소의 호출자·피호출자를 읽고 쓴다.
   다이어그램과 슈도 코드는 spec-format "다이어그램" 절의 조건에 맞을 때만 제안한다. 인프라·prod 변경이면 롤아웃 H3에 Blast radius,
   실패 시나리오, 롤백 방법과 걸리는 시간을 쓴다. 트러블슈팅은 spec-format "트러블슈팅 단계별 필수 항목"에서 지금 단계에 필요한 것만 쓴다
4. 예상 질문, 마일스톤, 작업 기록: 대화에서 나온 질문, 학습, 기각한 아이디어를 모은다

## 6단계: 검토

사용자가 원할 때마다 돈다. 횟수 제한은 없다. 5단계 중간에 특정 섹션만 검토해 달라고 해도 돈다.

**범위 정하기**: 사용자가 범위를 말하면 그 H2·H3만, 말하지 않으면 "전체"다. 아직 쓰지 않은 섹션은 리뷰어가 보지 않는다.

**라운드 N** (첫 검토가 1, 이후 run.json의 `review_round` + 1)
1. 리뷰할 버전을 고정한다. 이미 있는 라운드 파일은 덮어쓰지 않으며, 거부되면 번호를 올린다
   ```bash
   python3 $S snapshot {run_dir} --round <N>
   ```
   리뷰와 무관하게 지금 상태를 남기고 싶으면(큰 재작성 전) `snapshot {run_dir} --draft`
2. codex 예산 한 줄을 알리고(아래 "codex 예산"), 두 리뷰어를 **한 메시지에서 동시에** 띄운 뒤 완료 알림을 기다린다. 폴링하지 않는다
   ```bash
   python3 $C spec {run_dir} --round <N> --spec-type <유형> --ts-stage "<단계 또는 해당 없음>" --scope "<범위>"   # Bash run_in_background=true
   ```
   ```
   Agent(subagent_type="general-purpose", run_in_background=true, description="Spec review r<N>",
         prompt=<$SK/agents/agent-spec-review.md를 Read해 {run_dir}, {round}=N, {prev}=N-1, {spec_type}, {ts_stage}, {scope}, {repo_path} 치환.
                N=1이면 1.5절을 지운다>)
   ```
   리뷰어에게 기대 판정이나 자기 평가("이 부분은 괜찮다")는 주지 않는다. 한 리뷰어가 실패하면(codex usage limit, 타임아웃) 1회 재시도하고,
   그래도 실패하면 남은 리뷰어 결과로 진행하고 사용자에게 알린다
3. 집계한다. 이 명령이 run.json의 `review_round`를 N으로 올린다
   ```bash
   python3 $S reviews {run_dir} --stage spec --round <N>
   ```
4. 교차 검증: 양쪽 다 성공했고 어느 쪽이든 blocker·major가 있으면, 서로의 blocker·major를 상대가 검토한다. 한 메시지에서 동시에 띄운다
   ```bash
   python3 $C spec {run_dir} --round <N> --xcheck      # codex가 Claude 지적을 검토, Bash run_in_background=true
   ```
   ```
   Agent(subagent_type="general-purpose", run_in_background=true, description="Cross-check r<N>",
         prompt=<$SK/agents/agent-crosscheck.md를 Read해 {run_dir}, {stage}=spec, {round}=N, {repo_path} 치환>)
   ```
   다시 `reviews`를 돌리면 `cross_check`에 판정별 건수, 이견(`disputed`), 빠진 검토(`not_assessed`)가 나온다

**판정과 반영**
1. 모든 issue id를 `adjudication.md`에 `issue_id | 수용 / 기각 / 보류 | 근거 | 반영 위치`로 한 줄씩 판정한다. `reviews`의 `undecided_ids`가 빌 때까지
   - 기각은 근거(파일:줄, claim id, 측정)가 있을 때만 한다. 끝내려고 기각하지 않는다
   - 보류는 사용자 결정이 필요한 것이다. 스펙의 해당 위치에 `(미정: ...)`으로 드러낸다
   - 리뷰어의 `fix`는 제안이지 근거가 아니다. 사실·메커니즘을 바꾸는 blocker·major는 반영 전에 리서치 원문(`sources/*.txt`, `claims.jsonl`)이나
     공식 문서를 직접 대조하고 근거 칸에 대조한 출처를 쓴다. 대조할 수 없으면 보류한다
   - 교차 검증: `valid`는 원문 대조가 맞으면 수용, `partial`은 수용하되 `corrected_fix`와 원래 수정안 중 원문이 지지하는 쪽으로,
     `invalid`는 원문을 직접 대조해 검토자가 맞으면 기각, 원 지적이 맞으면 검토자가 틀린 이유를 쓰고 수용, 가를 수 없으면 보류.
     근거 칸에 교차 검증 결과를 함께 쓴다(예: `xcheck partial, corrected_fix 채택, sources/s12.txt 대조`)
2. 판정 결과를 사용자에게 1~3개씩 나눠 보인다. 지적이 사용자가 고른 선택을 바꾸면 반영하지 않고 보류로 돌려 `(미정: 사용자, 무엇을 보고,
   리뷰의 추천)`과 Q 항목으로 드러낸 뒤 사용자가 고르게 한다
3. 수용한 지적을 `spec.md`에 반영하고 `adjudication.md`의 반영 위치 칸을 채운다(비어 있으면 미반영으로 센다).
   `expected_questions`는 예상 질문에 합친다(중복 제거)
4. 출력한다(위 "출력"). 메타 줄 칩이 미해결(심각도별), 반영, 보류, 기각을 나눠 보인다
5. 사용자에게 돌아간다. 다음 라운드는 사용자가 원할 때 돈다. 마지막 라운드의 수정이 다시 리뷰되지 않은 채 끝나면, 수용한 blocker·major 수정만
   Claude 서브에이전트로 "직전 수정 검증"(agent-spec-review.md 1.5)을 한 번 더 돌릴지 묻는다

## 마무리 보고

사용자가 끝내자고 하면 한 번 보고한다.

1. 최종본 Artifact 링크(같은 경로로 마지막으로 재게시한 것)와 `spec.md` 전문. **전문은 여기서 한 번만 붙인다**
2. 사용자가 정해야 할 것: lint의 `stats.undecided_h3`와 본문 `(미정: ...)` 항목을 판단 기준과 추천과 함께. 마지막 `reviews`의
   `unresolved_blocker_major`와 `on_hold_blocker_major`도 쓴다. 없으면 생략
3. 마지막 줄에 회고 권장 문구를 그대로 붙인다(eng-note 모드에서는 호출한 스킬이 붙이므로 생략):
   `작업을 마치면 /task:review로 성과 측정, PAR, 성장 회고를 남겨 두세요(개인 Task 본문에 저장됩니다).`

**eng-note 모드의 매핑**: `notion:add-engineering-note`가 호출했을 때만 아래 sections 키로 옮긴 결과를 돌려준다. 저장과 출력은 호출한 스킬이 한다(중복 출력 방지).

| Tech Spec | sections 키 |
|-----------|-------------|
| 문제 정의의 본질과 이 시스템에서 드러나는 방식 | `problem` |
| 문제 정의의 왜 사슬과 원인 가설(확정된 원인과 근거), `(원인 미확인)` 후보 | `root_cause` |
| Goals의 `**가설**` + Key Result | `value` (`가설:` / `Key Result:` 라벨) |
| Background의 `**현재 상태**`, 설계·구현의 변경 후와 바뀌는 것 | `before` / `after` / `changes` |
| Goal / Non-Goal | `goals` / `non_goals` |
| 설계의 주제별 H3(근거와 고민 토글 포함), 예상 질문 | `design` (H3는 `###` 유지, 예상 질문은 `### 예상 질문`) |
| 구현의 검증 | `design`의 `### 검증 설계` |
| Todo + 마일스톤, 롤아웃 계획의 롤백 | `plan` (롤백은 마지막 `롤백:` 불릿) |

키별 작성 기준은 `notion:add-engineering-note` Step 3이 정본이다.

## codex 예산

이 절이 codex 사용량의 유일한 기준이다. 모델과 effort는 스크립트 기본값을 쓴다(`codex_review.py --help`).

- codex는 ChatGPT 플랜의 5시간 한도와 주간 한도(다른 제품과 공유)가 둘 다 남아야 호출된다. 실측: 호출 1회 약 5만~11만(평균 약 6만) 토큰,
  약 71만 토큰(12회)에 5시간 한도가 소진됐다. 검토 한 라운드는 리뷰 1회, 교차 검증까지 하면 2회다
- **codex를 부르기 전에** 채팅에 한 줄: `codex 예정: <리뷰/교차 검증> <호출 수>회 × 약 6만 = 약 <N>만 토큰`.
  이번 5시간 창 누적 예상이 약 60만을 넘으면 진행 전에 사용자에게 묻는다(사용량: https://chatgpt.com/settings/usage)
- 한도에 걸리면(`codex_usage_limit (try again at HH:MM)`) 완료된 결과는 지우지 않고, 해제 시각을 알린 뒤 사용자가 고르게 한다:
  해제 후 재개 / Claude 리뷰어만으로 진행
- research:deep 안의 codex 사용은 research:deep이 자기 기준으로 관리한다

## 주의사항

- codex 호출은 Bash 포그라운드 한도(600초)를 넘기 쉬우므로 반드시 `run_in_background=true`로 실행한다. `codex` 셸 alias를 직접 쓰지 않는다(스크립트가 `-s read-only`로 실행)
- 과거 Obsidian 스펙은 `tasks:tech-spec-ops`가 다룬다. 이 스킬은 Obsidian에 저장하지 않는다
