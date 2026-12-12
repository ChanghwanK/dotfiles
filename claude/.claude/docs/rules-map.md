# 규칙 정본 지도

규칙별 정본 위치를 정한 지도입니다. 원칙(정본 1곳, 메모리에는 사실만, 개정 기준)은 아래 "규칙 생애주기"가 정본입니다. 전역 CLAUDE.md에는 상시 적용할 한 줄만 둡니다.

## 정본과 로딩 방식

표의 상대 경로는 `~/.claude/` 기준입니다. 한 행 안에서 스킬 뒤에 나오는 `references/...`, `assets/...`는 그 행의 스킬 폴더 기준입니다.

| 규칙 범주 | 정본 | 로딩 |
|-----------|------|------|
| 우선순위, 응답 기본값, 조건부 덧붙임, 엔지니어링 철학(사용자가 선호하는 방식, 강제 규칙이 아닌 공유 관점), 작업 원칙, Hypothesis-First 적용 범위, 하드 가드레일, 라우팅 표, 세션과 플랜(플랜 모드 진입 조건), 규칙 생애주기 | `~/.claude/CLAUDE.md` | 상시 |
| 문제와 원인 가설, 해결 가설, 근본 원인 사슬(5 Whys), 검증 목록(항목을 뽑는 곳·칸·합의), 2026-12-11 측정 뒤 핵심 규칙만 남김, 2026-12-12 문서 `hypothesis-first.md`를 원칙 세 개로 나눔 | cstack 원칙 `principle-problem-statement`(문제, 원인 가설), `principle-verification-list`(해결 가설, 검증 목록), `principle-fix-root-causes`(근본 원인 사슬). 경로는 `~/workspace/agent-plugins/cstack/skills/principle-<이름>/SKILL.md` | Read (CLAUDE.md 라우팅 표). 검증 규칙은 두 정본으로 나뉜다: 무엇을 검증하나는 `principle-verification-list`, 시나리오 문장 형식은 `verification-scenario.md`. `plan-format`·`spec-format`·리뷰 프롬프트는 배치와 포인터만 둔다 |
| 문제 쓰는 법(원칙, 원인 가설, 구성 요소). 창구별 칸 배치는 아래 "문제 창구 (이 환경)"과 `spec-format.md` | `~/workspace/agent-plugins/cstack/skills/principle-problem-statement/SKILL.md` | Read (CLAUDE.md 라우팅 표) + 포인터(tech-spec·Jira 템플릿·plan-format). 창구는 칸 배치만 정하고, `scripts/check_problem_ssot.py`가 포인터를 검사한다 |
| 검증 시나리오·테스트 케이스·DoD 판정 기준 문장 | `~/workspace/agent-plugins/cstack/docs/verification-scenario.md` | Read |
| 작업 계획·작업 결과 검토용 HTML 문서(형식 요구사항, 참고 금지 자료) | `docs/review-html.md` | Read (CLAUDE.md 라우팅 표) |
| 서브 에이전트·Codex 독립 리뷰 요청(사용 맥락은 주고 작성자 관점은 빼는 1차 리뷰, 2차 요구 대조, brief 형식, 결과 합치기) | `skills/review:blind/SKILL.md` | Skill (CLAUDE.md 라우팅 표, 사용자 호출). |
| 실행 계획(Todo)과 큰 작업의 분해(단계 > Task > 하위 항목), 판단 조건 3가지, Task 완료 조건(As-is → To-be)·연결된 결정·판정 근거, 선행관계와 순서 | `skills/task:split/SKILL.md` | Skill (사용자 호출) |
| 플랜 섹션 순서·이름, 플랜 TODO 운영(`plan-todo.py`) | `docs/plan-format.md` | 훅 (PostToolUse `EnterPlanMode`) + Read (CLAUDE.md 라우팅 표). Shift+Tab으로 켜면 훅이 돌지 않아 라우팅 표의 Read로 받는다 |
| 코드·작업 원칙 본문(원칙 하나에 스킬 하나, 19개. 설계: 자료 구조 먼저, 덜어내기, 호출자 이전 후 삭제, 도구 만들기. 의도: 이름, 주석. 경계: 판단의 자리, 경계에서 검증, 책임 경계, 부수효과 격리, 멱등성, 함수 추출, 추상화. 검증: 실물 증명, 근본 원인, 전제 시험, 숫자 설명, 동작 테스트, 변경 안전성) | `~/workspace/agent-plugins/cstack/skills/principle-<이름>/SKILL.md` (cstack 플러그인) | Read (CLAUDE.md 라우팅 표와 `agentic-mode`의 Principles 목차가 가리킴. 모델 자동 호출 막음) |
| 작업 하나의 전체 순서(grill → spec → ticket → 구현 → retro), 원칙 목차, 멈춤 조건, 서브 에이전트 규칙, 작업 종류별 플레이북 | `~/workspace/agent-plugins/cstack/skills/agentic-mode/SKILL.md`, `~/workspace/agent-plugins/cstack/skills/agentic-mode/playbooks/` (cstack 플러그인) | Skill (사용자 호출만) |
| 끝난 세션을 돌아보고 에이전트 환경의 개선 후보를 내는 절차(분류 8가지: 찾아가기, 자동 검사, 리뷰 기준, 절차, 항상 읽히는 지침, 효과 없는 문장, 도구 비용, 정보 접근. 기계적 위반은 검사로, 판단만 글로) | `~/workspace/agent-plugins/cstack/skills/retro/SKILL.md` (cstack 플러그인) | Skill (agentic-mode 5단계, 사용자 호출) |
| 판단 로직이 있는 기능의 구현 절차, BE·FE 공통(0. 범위 → 1. 구현과 동작 테스트 → 2. 리팩터링 → 3. 독립 리뷰 → 4. 반영 → 5. QA와 보고). 멈춤은 되돌리기 어려운 것에만. 경계·불변식 변경은 먼저 `domain-modeling`. 레포 규칙 문서가 우선. 규칙은 원칙 Decision Placement·Behavior Tests, 형태별 차이는 `references/backend.md`·`references/frontend.md`(사례는 `*-examples.md`) | `~/workspace/agent-plugins/cstack/skills/to-code-implements/SKILL.md`, 전용 에이전트 `~/workspace/agent-plugins/cstack/agents/to-code-implements-reviewer.md` (cstack 플러그인) | Skill (description 트리거, 사용자 호출) |
| 인프라·대응(CVE, EOL, 만료)·트러블슈팅 해결 설계 스펙의 실행 절차(스펙의 단계 표를 환경별 한 행씩: 변경과 사전 확인 → 첫 행 리뷰 → PR과 검증 → 관찰 → 종료). 머지·sync는 사용자, terraform apply는 사용자가 명시하면 게이트 스크립트(`hooks/tf_gated_apply.sh`)로 Claude가 하고 삭제·교체는 훅이 막아 사용자가 한다. 관찰 기간은 잡을 신호와 그 뒤 결정이 있을 때만(spec-format 단계 표). 원인 미확인 트러블슈팅은 to-tech-spec 재개로 돌려보냄. 인프라 판단 기준은 devops-work, 단계 표·검증 형식은 spec-format | `~/workspace/agent-plugins/cstack/skills/to-infra-implements/SKILL.md`, 전용 에이전트 `~/workspace/agent-plugins/cstack/agents/to-infra-implements-reviewer.md` (cstack 플러그인) | Skill (description 트리거, 사용자 호출) |
| DevOps·SOCRA 작업 방식(GitOps, prod 체크리스트, 알럿·runbook, ROI, 내재화 가중치, 레거시 재설계) | `docs/devops-work.md` | 훅 (SessionStart, 인프라 레포 cwd) |
| kubectl context·네임스페이스·리포지토리 지도 | `docs/kubectl-contexts.md` | 훅 (devops-work와 함께) |
| Notion·Claude Docs 문서 문장·포맷, 쉬운 표현(소제목·라벨·열 이름. Tech Spec·Jira·Task에도 적용) | `~/workspace/agent-plugins/cstack/docs/notion-writing-style.md` | Read. 한 줄 요약은 CLAUDE.md 응답 기본값(상시). Tech Spec은 `spec_tool.py lint`가 사례 표의 표현을 경고로 잡고 리뷰어가 새 표현을 본다 |
| Jira 티켓 유형별 템플릿, Space 고르기(PLE·PLEYOYO)와 필드 관례 | `docs/jira-ticket-template.md` | Read (CLAUDE.md 라우팅 표, weekly:plan, to-ticket) |
| 이력서 bullet | `docs/resume-format-convention.md` | Read (task:review, resume:bullet) |
| 경력기술서·성과평가 PAR | `docs/par-format-convention.md` | Read |
| 면접 준비·학습 세션·브리핑 같은 개인 업무 방식 | `docs/personal-workflow.md` | Read |
| Claude의 terraform 삭제 차단(destroy, -destroy, planfile 없는 apply, 삭제·교체가 있는 planfile apply, atlantis apply 코멘트, 그런 apply를 담은 .sh 실행) | `hooks/tf-apply-guard.sh` → `hooks/tf_apply_guard.py`. 예외로 허용하는 게이트 스크립트는 `hooks/tf_gated_apply.sh` 하나 | 훅 (PreToolUse Bash, 차단. 문자열 검사라 변수 치환·eval·subprocess 우회는 못 막음) |
| 큰 출력(이미지·스크린샷, grafana·victoriametrics 조회)의 서브에이전트 위임 안내 | `scripts/nudge-delegate.py` (안내 문구·기준 횟수) | 훅 (PreToolUse, 메인 세션에서 같은 종류 3번째 호출부터 안내, 차단 없음) |
| 팀 운영 표준(GitOps 가드레일, 팀 원칙, wiki 규칙) | kubernetes 레포 `CLAUDE.md`, `devops-wiki/` | 프로젝트 로딩 (팀 소유, 개인 문서가 바꾸지 않음) |
| 사실·결정 이력·사례(누가 무엇을 언제 정했나, 장애 기록) | 프로젝트 auto memory | 상시 (MEMORY.md는 목차만) |

## 문제 창구 (이 환경)

문제 쓰는 법의 정본은 cstack 플러그인의 원칙 `principle-problem-statement`이고, 그 원칙은 칸 배치를 담지 않습니다(Tech Spec의 칸은 `to-tech-spec`의 `spec-format.md`). 이 환경에서 더 쓰는 창구의 배치는 아래와 같습니다. 창구를 더하거나 칸을 바꾸면 이 표를 먼저 고칩니다.

| 창구 | 칸 정본 | 쓰는 요소와 자리 |
|---|---|---|
| Jira 티켓 (`to-ticket`) | `docs/jira-ticket-template.md` | `문제 정의`에 현상과 영향, 핵심 문제. `원인`에 원인(구체 설정과 메커니즘) |
| 플랜 | `docs/plan-format.md` "문제와 가설" | 핵심 문제와 근거, 풀 가치. 원인을 알면 함께 |
| 문제 정의 연습 (`task:problem-coach`) | `agents/agent-coach.md` 판정 기준 | 현상과 영향(관측, 영향), 원인과 핵심 문제(연결, 범위. 코치는 이 둘을 "구조"라고 부른다). 나머지 요소는 판정하지 않는다. 연습이 목적이라 갈림길이 없어 보여도 대안 설명과 구분하는 관측을 항상 요구한다 |

반영처:

- 플랜: `## 문제와 가설`, `## 검증 목록` (형식은 `docs/plan-format.md`)
- Task: `문제` / `근본 원인` / `기대 가치` 섹션(섹션 이름은 Notion 템플릿이 정함). `기대 가치`에는 `Key Result:`(또는 `완료 기준:`)만 둔다. 해결 가설은 `작업 Context`의 `해결 가설:`에 둔다

포인터를 두는 파일(`scripts/check_problem_ssot.py`가 이 목록을 읽는다. 창구를 더하면 여기에 경로를 더한다):

- `~/workspace/agent-plugins/cstack/skills/to-tech-spec/SKILL.md`
- `~/workspace/agent-plugins/cstack/skills/to-tech-spec/assets/spec-format.md`
- `docs/jira-ticket-template.md`
- `skills/to-ticket/SKILL.md`
- `docs/plan-format.md`
- `skills/task:problem-coach/SKILL.md`
- `skills/task:problem-coach/agents/agent-coach.md`

## 규칙 생애주기

- 규칙 하나에 정본 하나를 둔다. 위치는 이 문서이고, 다른 곳에는 포인터만 둔다
- 교정을 받으면 정본을 고친다. 메모리에는 규칙 문장을 쓰지 않는다(사실, 결정 이력, 사례만). 장애 기록의 "교훈" 절은 사례의 일부로 둘 수 있고, 반복 적용할 규칙은 정본으로 옮긴다
- 규칙을 더할 때는 같은 목적의 기존 규칙을 찾아 합치거나 지운다. 사례와 개정 이력은 본문에 넣지 않는다
- 상시 로드(CLAUDE.md)에는 거의 모든 턴에 적용되는 규칙만 둔다. 특정 작업에서만 쓰는 규칙은 docs·스킬로 보내고 라우팅 표에 포인터를 둔다. 스크립트·훅으로 강제할 수 있는 규칙은 지시문 대신 강제 장치로 옮긴다
- 효과는 `scripts/measure_rules.py`(분량), `scripts/measure_response_addons.py`(응답)로 잰다. 개정은 이 측정의 집계를 근거로 한다

## 층 경계

- 개인 문서(`~/.claude/`)는 팀 문서(`devops-wiki/`)를 가리킬 수 있습니다. 팀 문서는 개인 문서를 가리키지 않습니다. 팀원 세션에는 개인 문서가 없기 때문입니다.
- 전역 CLAUDE.md는 특정 프로젝트의 경로나 메모리 파일을 가리키지 않습니다. 프로젝트 전용 규칙은 훅이 그 프로젝트에서만 주입하는 docs에 둡니다.
- 다른 문서를 장 번호("9장", "8장")로 가리키지 않고 섹션 이름으로 가리킵니다.

## 제거한 규칙 (다시 제안하지 않음)

| 규칙 | 제거일 | 이유 |
|------|--------|------|
| Source-First: 원리 질문에 답하기 전 웹 1차 자료 대조 강제 | 2026-09-11 | 모든 원리 질문을 느리게 만드는 병목. 검증은 `/review`를 명시 호출할 때만 한다 |
| 복귀 재브리핑 훅(15분 임계) | 2026-10-17 | 장시간 턴마다 발화해 노이즈가 됨 |
| 로컬 Todo 시스템(todo_store, TUI, todo 스킬) | 2026-09-18 | 할 일을 Notion Task로 단일화 |
| `tasks:capture` 스킬(Notion Task 캡처 절차와 섹션별 작성 기준) | 2026-12-12 | 사용자 결정으로 삭제 |
| `tasks:manage` 공용 스크립트(`notion-task.py`, `task-progress.py`) | 2026-12-12 | 사용자 결정으로 삭제. Task DB 조회와 본문 쓰기는 Notion 도구(`mcp__notion-personal__*`)로 한다 |
| `task:keyresult` 스킬(Goals·Key Result·완료 기준 작성 기준, 세 칸 구분) | 2026-12-12 | 사용자 판단: 규칙 없이도 모델이 잘 쓴다. 창구(Jira 템플릿, spec-format)에 적힌 형식 한 줄씩만 남김. 결정 이력은 메모리 `feedback_goals_kr_todo_structure` |
| 하드 가드레일 "플랜 TODO --plan-id" 지시문 | 2026-12-09 | `plan-todo.py` check·uncheck가 id 없이는 거부하도록 바꿔 지시문이 필요 없어짐 |
| 작업 원칙: 반복 작업 자동화 제안, PR ready, 판단은 사용자가, 이전 결론 재사용 금지 | 2026-12-09 | 말미 제안 1줄·`git:pr` 스킬·Claude Code 기본 동작과 중복, 또는 적용 범위가 좁은 사례 규칙 |
| 응답 기본값: 이모지 금지 | 2026-12-09 | Claude Code 시스템 프롬프트의 기본 동작과 중복 |
| Hypothesis-First 응답 규칙: 문제가 있는 작업마다 응답에 문제와 가설을 쓰기, 경량 등급(문제·가설·검증 세 줄) | 2026-12-12 | 사용자 결정. 문제와 가설은 전체 등급 작업과 문서 창구에서만 쓴다 |
| 실행 단계 3개 이상이면 플랜 모드 자동 진입(task:resume 실행 경로 포함) | 2026-11-26 | 거의 모든 작업이 기준에 걸려 플랜 오버헤드가 커짐. 플랜 모드는 사용자가 켤 때만 쓴다 |

## 충돌 해소 기록 (2026-10-22)

결정은 아래 정본 문장에 반영했습니다. 이 표는 어디에 반영했는지만 기록합니다(내용은 정본을 봅니다).

| 충돌 | 반영한 정본 |
|------|-------------|
| 두괄식 대 "문제와 가설 먼저" | 2026-12-12 응답 규칙 삭제로 해소(문제와 가설은 문서 창구와 전체 등급에서만 쓴다) |
| 간결한 답 대 위험 3종·알럿·runbook·트레이드오프 자동 첨부 | CLAUDE.md "우선순위", "응답 기본값", "조건부 덧붙임"; devops-work.md "변경을 제안하거나 만들 때" |
| 말미 제안 1줄 대 여러 제안 규칙 | CLAUDE.md "조건부 덧붙임" 응답 말미 행 |
| 정정·한계 대 "물어본 것만" | CLAUDE.md "응답 기본값" |
| 학습 경로 우선 대 사용자 선택 | devops-work.md "내재화 가중치" |
| 최소 변경 대 전면 재설계 | CLAUDE.md "하드 가드레일" Surgical Changes; devops-work.md "레거시 재설계" |
| 메커니즘 깊이 대 소스 다이빙 금지 | CLAUDE.md "응답 기본값" |
| 첫 줄 추천 하나 대 조건부 추천 | CLAUDE.md "응답 기본값"; plan-format.md "옵션 비교" |
| 경량 등급 대 필수 필드 | 2026-12-12 경량 등급 삭제로 해소 |
| 이해 점검 발동 범위(응답 대 플랜) | CLAUDE.md "조건부 덧붙임"; personal-workflow.md "이해 점검 형식"; plan-format.md "이해 점검 섹션" |
| 사용자의 빠른 길 선택 대 prod 체크리스트 | devops-work.md "변경을 제안하거나 만들 때" |
| 전역 이모지 규칙 대 프로젝트 CLAUDE.md 출력 형식 | 2026-12-09 전역 규칙 삭제(Claude Code 기본 동작이 요청 없으면 이모지를 쓰지 않음). 프로젝트 출력 형식이 곧 요청이 된다 |
| 응답 격식체 대 Notion 평서체 | CLAUDE.md "응답 기본값"; notion-writing-style.md "문장" |
| 새 위험을 둘 곳(한계 대 위험과 롤백) | plan-format.md "위험과 롤백" |
| 세션 = 작업 1개 대 연속 작업 | CLAUDE.md "세션과 플랜" |
