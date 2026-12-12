---
name: to-tech-spec
description: |
  인프라/DevOps·트러블슈팅·기능 개발·대응(CVE, EOL, 만료) Tech Spec을 사용자와 함께 쓰는 스킬. 배경 파악 → 문제 정의 → Objective와 목표·성공 기준 → 해결 방법 찾기
  (research:deep 후 후보 비교, 사용자가 선택) → 설계·구현 작성 → 검토의 6단계를 사용자가 "넘어가자"고 할 때마다 진행한다.
  결정은 사용자가 하고 Claude는 비교와 추천까지만 하며, 결과는 구현 스킬(to-code-implements, to-infra-implements)이 멈추지 않고 실행할 수 있는 형태로 HTML Artifact에 낸다.
  사용 시점: (1) 인프라 변경 계획 수립, (2) 설계 의사결정 구조화, (3) 트러블슈팅 조사와 해결 설계, (4) 대화 내용을 스펙으로 정리.
  트리거 키워드: "tech spec", "테크 스펙", "기술 스펙", "스펙 문서", "tech-spec 작성", "/to-tech-spec".
allowed-tools:
  - Bash(python3 /Users/changhwan/.claude/skills/to-tech-spec/scripts/spec_tool.py *)
  - Bash(cp *)
  - Bash(python3 /Users/changhwan/.claude/skills/tasks:manage/scripts/notion-task.py read-page *)
  - Skill
  - Agent
  - Artifact
  - Read
  - Write
  - Edit
---

# to-tech-spec

`S=/Users/changhwan/.claude/skills/to-tech-spec/scripts/spec_tool.py`. 작성법 정본은 `assets/spec-format.md`(구성, 분량, 다이어그램, 섹션별 다룰 내용, 다듬을 때 보는 질문)이고 시작할 때 Read한다. 문체는 `~/.claude/docs/notion-writing-style.md`. Notion에는 쓰지 않는다.

## 원칙

- **결정은 사용자가 한다.** 선택 지점마다 옵션별 장단점, 트레이드오프, 추천을 보이고 사용자가 고른 것만 확정으로 쓴다. 표시는 `(채택: 근거)`와 `(미정: 판단 기준, 추천)` 둘이고, 버린 안은 `~~안~~ 기각: 이유`로 남긴다. 채택 근거는 결정을 가른 Goal·제약·R번호·측정 한 줄이다(설계 H3에서는 바로 아래 `왜:`가 그 근거다). 리뷰 때문에 선택이 바뀌면 사용자가 다시 고를 때까지 `(미정)`이다. 묻는 형식: 질문마다 번호와 추천 답을 달고 "네"면 추천을 채택하게 쓴다. 조회로 알 수 있는 사실은 묻지 않고 직접 찾는다
- **문제가 먼저다.** 핵심 문제 문장은 사용자가 정한다. Claude는 "왜"를 내려간 깊이가 다른 후보 2~3개와 추천을 먼저 제안하고, 사용자가 정해 온 해결책을 뒤집어 문제로 쓰지 않는다. 쓰는 법과 게이트는 `~/.claude/docs/hypothesis-first.md` "문제" 절
- **섹션 루프로 다듬는다.** 섹션마다 초안 → 약한 곳 1~3개("지금 문장 → 고친 예") → 사용자 의견 → 반영 → 출력. 단계 전환은 사용자가 "넘어가자"고 할 때만이고, 단계를 마칠 때 정한 것 2~3줄을 보인다
- **근거는 기록된 것만 쓴다.** 외부는 출처, 확인한 버전, 적용 조건. 사내 사실은 조회한 측정·파일만. 원인을 측정하지 못했으면 `(원인 미확인)`. 분량은 위험 크기에 맞춘다(spec-format "분량")
- **구현에 넘길 형태로 끝낸다.** 넘기는 조건은 되돌리기 어려운 `(미정)`이 0개이거나 사용자가 남긴다고 명시한 것이다. 기능 개발은 결정, QA 시나리오, 구현 단위를, 인프라·대응·트러블슈팅은 단계 표를 갖춘다. 구현 스킬은 spec에 없는 되돌리기 어려운 결정에서만 멈추므로, 여기서 비워 둔 결정이 곧 구현의 멈춤이 된다

## 입력별 시작

- 자료(Jira, Task, `/grill-me` 결과)를 받으면 충분한 섹션은 옮기고 빈 곳만 일반 절차로 쓴다. 다시 묻지 않고, 판단에 쓰는 측정값은 다시 조회한다. 원래 자료를 고칠지는 사용자에게 묻는다
- 재개할 실행 폴더의 `run.json`이 `final: notion`이면 spec.md를 고치거나 render하지 않는다. 설계 변경은 비교와 추천을 채팅으로 내고, 반영은 사용자가 Notion에서 한다
- 급한 작업("급하다", "먼저 막자")은 선조치에 필요한 섹션만 묶어 먼저 쓰고 H1 아래 `진행: 선조치 먼저`를 둔다. Blast radius, 롤백과 걸리는 시간, 적용 후 통과 기준은 줄이지 않는다. 적용은 이 스킬이 하지 않는다

## 단계

1. **배경 파악**: 주제, 대상, 산출물 종류를 뽑고 spec-format "구성 조율"의 네 질문으로 출발 구성을 제안해 사용자가 정한다. 실행 폴더를 만든다(`python3 $S init <slug> --title "<제목>"`, 같은 slug가 있으면 그 폴더로 재개). 사내 조사는 필요한 것만 직접 하거나 Explore로 하고, kubernetes 레포면 `devops-wiki/INDEX.md`에서 관련 문서를 찾는다. `**현재 상태**`를 쓴다
2. **문제 정의**: 원칙 2대로 쓴다. 대응 유형(문제가 주어진 작업)은 spec-format "대응 유형의 구성"을 따르고 영향 범위와 침해 여부를 직접 조회한다. 원인을 모르면 핵심 문제를 `(원인 미확인)`으로 두고 진행한다
3. **목표·성공 기준**: Objective 한 문장, Goal, KR 또는 완료 기준. 형식은 `task:keyresult`. 지표형 KR은 현재값을 조회해 `현재값 → 목표값`으로 쓴다
4. **해결 방법 찾기**: 설계를 가르는 질문으로 `research:deep`을 호출해 끝까지 돌게 두고(`python3 $S link-research {run_dir} <research 폴더>`), 기존 방식 유지를 포함한 후보 비교와 추천을 보여 사용자가 고르게 한다. 작은 질문은 공식 문서를 직접 본다
5. **설계·구현**: spec-format "다룰 내용"에서 고른 H3 목록에 동의를 받고 H3마다 섹션 루프를 돈다. 주된 결정 뒤에 `해결 가설:` 한 줄을 쓴다. 경계나 불변식이 바뀌면 `domain-modeling`을 호출한다. 인프라·prod 변경은 Blast radius, 실패 시나리오, 롤백을 쓴다. 구현 단위나 단계 표를 사용자가 확정할 때까지 고친다
6. **검토**: 사용자가 원할 때 `review:blind`로 돌린다. 지적마다 `adjudication.md`에 `id | 수용 / 기각 / 보류 | 근거 | 반영 위치`로 판정한다. 기각은 근거(파일:줄, 측정, "위험 대비 과함"과 그 이유)가 있을 때만, 사용자 선택을 바꾸는 지적은 보류로 돌려 사용자가 고른다

## 출력과 마무리

- 섹션 루프와 검토 반영마다 `python3 $S lint {run_dir}` → `python3 $S render {run_dir}` → `cp {run_dir}/spec.html <scratchpad>/<slug>-tech-spec.html` → 같은 경로로 Artifact 재게시(첫 게시 URL은 `run.json`의 `artifact_url`). HTML은 render만 만든다. 새 그림은 보이는지 사용자에게 한 줄로 확인한다
- 마무리 보고: Artifact 링크와 `spec.md` 전문(한 번만), 남은 `(미정)`, 최종본을 Notion으로 옮겼으면 `python3 $S set-final {run_dir} --notion <URL>`, 실행 안내 한 줄(기능 개발은 `/to-code-implements <실행 폴더>/spec.md [단위 번호]`, 인프라·대응·원인 확정 트러블슈팅은 `/to-infra-implements <실행 폴더>/spec.md`, final이 notion이면 `<Notion URL> <실행 폴더>`), 마지막 줄 `작업을 마치면 /task:review로 성과 측정, PAR, 성장 회고를 남겨 두세요(개인 Task 본문에 저장됩니다).`
