# 규칙 정본 지도

규칙별 정본 위치를 정한 지도입니다. 원칙(정본 1곳, 메모리에는 사실만, 개정 기준)은 전역 CLAUDE.md "규칙 생애주기"가 정본입니다.

## 정본과 로딩 방식

| 규칙 범주 | 정본 | 로딩 |
|-----------|------|------|
| 우선순위, 응답 기본값, 조건부 덧붙임, 작업 원칙, Hypothesis-First 경량 등급, 하드 가드레일, 라우팅 표, 세션과 플랜(플랜 모드 진입 조건), 규칙 생애주기 | `~/.claude/CLAUDE.md` | 상시 |
| 문제와 가설, 원인 가설 단계, 근본 원인 사슬(5 Whys), 검증 목록(항목·칸·합의·날짜 자격), 판정과 갱신 | `docs/hypothesis-first.md` | Read (CLAUDE.md 라우팅 표) |
| 검증 시나리오·테스트 케이스·DoD 판정 기준 문장 | `docs/verification-scenario.md` | Read |
| 작업 계획·작업 결과 검토용 HTML 문서(형식 요구사항, 참고 금지 자료) | `docs/review-html.md` | Read (CLAUDE.md 라우팅 표) |
| 서브 에이전트·Codex 독립 리뷰 요청(사용 맥락은 주고 작성자 관점은 빼는 1차 리뷰, 2차 요구 대조, brief 형식, 결과 합치기) | `skills/review:blind/SKILL.md` | Skill (CLAUDE.md 라우팅 표, 사용자 호출). 자체 리뷰 절차가 있는 스킬(`tasks:tech-spec`)은 그 스킬이 우선 |
| Task·업무 노트·Tech Spec의 Goals·Key Result 작성과 세 칸(Goals·KR·Todo) 구분 | `skills/task:keyresult/SKILL.md` | Skill (capture·eng-note·tech-spec·grill-me가 포인터로 호출) |
| 실행 계획(Todo)과 큰 작업의 분해(단계 > Task > 하위 항목), 판단 조건 3가지, Task 완료 조건(As-is → To-be)·연결된 결정·판정 근거, 선행관계와 순서 | `skills/task:split/SKILL.md` | Skill (사용자 호출, eng-note `plan`·task:keyresult Todo 칸이 포인터로 호출) |
| 플랜 섹션 순서·이름, 플랜 TODO 운영(`plan-todo.py`) | `docs/plan-format.md` | 훅 (PostToolUse `EnterPlanMode`). 사용자가 Shift+Tab으로 플랜 모드를 켜면 도구 호출이 없어 훅이 돌지 않는다 |
| 코드 작성·리팩터링·테스트 품질(판단의 자리: 흐름 코드와 도메인 코드 포함) | `docs/code-quality-convention.md` | Read |
| 판단 로직이 있는 기능의 구현 절차, BE·FE 공통(0. 범위와 계약, tech spec에 있으면 가져옴 → 1. 구현과 동작 테스트 → 2. 리팩터링 → 3. Reviewer 독립 리뷰 → 4. 리팩터링 → 5. QA). 레포 자체 구현 절차가 있으면 그 절차에 양보. 규칙은 convention, 형태별 차이는 `references/backend.md`·`references/frontend.md`(사례는 `*-examples.md`) | `skills/to-code-implements/SKILL.md`, 전용 에이전트 `agents/to-code-implements-explorer.md`·`agents/to-code-implements-reviewer.md` | Skill (description 트리거, 사용자 호출) |
| DevOps·SOCRA 작업 방식(GitOps, prod 체크리스트, 알럿·runbook, ROI, 내재화 가중치, 레거시 재설계) | `docs/devops-work.md` | 훅 (SessionStart, 인프라 레포 cwd) |
| kubectl context·네임스페이스·리포지토리 지도 | `docs/kubectl-contexts.md` | 훅 (devops-work와 함께) |
| Notion·Claude Docs 문서 문장·포맷 | `docs/notion-writing-style.md` | Read |
| Jira 티켓 유형별 템플릿, Space 고르기(PLE·PLEYOYO)와 필드 관례 | `docs/jira-ticket-template.md` | Read (CLAUDE.md 라우팅 표, weekly:plan, jira:create-ticket) |
| 이력서 bullet | `docs/resume-format-convention.md` | Read (task:review, resume:bullet) |
| 경력기술서·성과평가 PAR | `docs/par-format-convention.md` | Read |
| 면접 준비·학습 세션·브리핑 같은 개인 업무 방식 | `docs/personal-workflow.md` | Read |
| 큰 출력(이미지·스크린샷, grafana·victoriametrics 조회)의 서브에이전트 위임 안내 | `scripts/nudge-delegate.py` (안내 문구·기준 횟수) | 훅 (PreToolUse, 메인 세션에서 같은 종류 3번째 호출부터 안내, 차단 없음) |
| 팀 운영 표준(GitOps 가드레일, 팀 원칙, wiki 규칙) | kubernetes 레포 `CLAUDE.md`, `devops-wiki/` | 프로젝트 로딩 (팀 소유, 개인 문서가 바꾸지 않음) |
| 사실·결정 이력·사례(누가 무엇을 언제 정했나, 장애 기록) | 프로젝트 auto memory | 상시 (MEMORY.md는 목차만) |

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
| 실행 단계 3개 이상이면 플랜 모드 자동 진입(task:resume 실행 경로 포함) | 2026-11-26 | 거의 모든 작업이 기준에 걸려 플랜 오버헤드가 커짐. 플랜 모드는 사용자가 켤 때만 쓴다 |

## 충돌 해소 기록 (2026-10-22)

결정은 아래 정본 문장에 반영했습니다. 이 표는 어디에 반영했는지만 기록합니다(내용은 정본을 봅니다).

| 충돌 | 반영한 정본 |
|------|-------------|
| 두괄식 대 "문제와 가설 먼저" | CLAUDE.md "Hypothesis-First" |
| 간결한 답 대 위험 3종·알럿·runbook·트레이드오프 자동 첨부 | CLAUDE.md "우선순위", "응답 기본값", "조건부 덧붙임"; devops-work.md "변경을 제안하거나 만들 때" |
| 말미 제안 1줄 대 여러 제안 규칙 | CLAUDE.md "조건부 덧붙임" 응답 말미 행 |
| 정정·한계 대 "물어본 것만" | CLAUDE.md "응답 기본값" |
| 학습 경로 우선 대 사용자 선택 | devops-work.md "내재화 가중치" |
| 최소 변경 대 전면 재설계 | CLAUDE.md "하드 가드레일" Surgical Changes; devops-work.md "레거시 재설계" |
| 메커니즘 깊이 대 소스 다이빙 금지 | CLAUDE.md "응답 기본값" |
| 첫 줄 추천 하나 대 조건부 추천 | CLAUDE.md "응답 기본값"; plan-format.md "옵션 비교" |
| 경량 등급 대 필수 필드 | CLAUDE.md "Hypothesis-First"; hypothesis-first.md "언제 쓰는가" |
| 이해 점검 발동 범위(응답 대 플랜) | CLAUDE.md "조건부 덧붙임"; personal-workflow.md "이해 점검 형식"; plan-format.md "이해 점검 섹션" |
| 사용자의 빠른 길 선택 대 prod 체크리스트 | devops-work.md "변경을 제안하거나 만들 때" |
| 전역 이모지 규칙 대 프로젝트 CLAUDE.md 출력 형식 | CLAUDE.md "응답 기본값", "우선순위" |
| 응답 격식체 대 Notion 평서체 | CLAUDE.md "응답 기본값"; notion-writing-style.md "문장" |
| 새 위험을 둘 곳(한계 대 위험과 롤백) | plan-format.md "위험과 롤백" |
| 세션 = 작업 1개 대 연속 작업 | CLAUDE.md "세션과 플랜" |
