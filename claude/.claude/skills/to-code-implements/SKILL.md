---
name: to-code-implements
description: |
  앱 코드에 업무 규칙(검증, 권한, 상태 전이, 판정)을 추가하거나 바꾸는 작업에서, 기능을 먼저 동작하게 만든 뒤 리팩터링·리뷰·QA로 판단의 자리를 정리한다.
  사용 시점: (1) API·유스케이스·컨트롤러·화면에 업무 규칙 추가, (2) 업무 규칙 변경이나 업무 규칙 버그 수정, (3) 판단이 쌓인 Service·핸들러·Reconcile·컴포넌트 리팩터링.
  트리거 키워드: "업무 규칙 추가", "도메인 로직", "검증 로직", "권한 체크", "상태 전이", "/to-code-implements".
  비대상: 판단 없는 CRUD·헬스체크·마크업·스타일, 알럿 규칙·정책 YAML·k8s 리소스·Helm·CI·IaC·셸 스크립트, 시각 디자인(frontend-design), 사후 리뷰(/code-review).
allowed-tools:
  - Read
  - Edit
  - Write
  - Glob
  - Grep
  - Agent
  - Skill
  - Bash(git *)
---

# to-code-implements

먼저 동작하게 만들고, 그 동작을 지키는 테스트를 고정한 뒤, 판단을 제자리로 옮긴다. 규칙의 정본은 원칙 Decision Placement(`~/workspace/agent-plugins/cstack/skills/principle-decision-placement/SKILL.md`)와 Behavior Tests(`~/workspace/agent-plugins/cstack/skills/principle-behavior-tests/SKILL.md`)이고, 시작할 때 두 본문을 끝까지 읽는다. 그 밖의 원칙은 `agentic-mode`의 Principles에서 해당하는 것만 읽는다. 레포의 규칙 문서(`CLAUDE.md`, `CODE_CONVENTION.md` 등)가 있으면 그쪽이 우선이다.

## 멈춤

되돌릴 수 있으면 진행하고 보고에 적는다. 아래에서만 멈추고 선택지와 추천을 보인다.

- 계약·스키마·파괴적 변경(drop, rename, 타입 축소)이 spec에서 채택되지 않았다
- 실행이 공용 DB, 외부 API, 운영 자격 증명을 가리킨다
- 1단계 테스트의 단언·기대값을 바꿔야 한다(동작이 바뀐다)
- 같은 실패가 세 번 고쳐도 남는다

## 흐름

0. **범위**: 입력이 spec이면 그 결정·QA 시나리오·구현 단위를 따른다(단위 번호를 받으면 그 단위만). 경계나 불변식이 바뀌는 변경이면 먼저 `domain-modeling`으로 모델을 확정한다. 변경 전에 테스트와 검사 명령을 한 번 돌려 기준선을 남긴다.
1. **구현과 동작 테스트**: 가장 직관적으로 완성한다. 규칙마다 정상 1개와 실패·경계 1개 이상을 레포 관용의 가장 바깥 수준에서 쓰고, 내부 협력 객체의 호출 여부는 검증하지 않는다. 실패·경계 테스트마다 지키는 판단을 잠시 뒤집어 테스트가 실패하는지 보고 되돌린다. 범위 밖 결함은 고치지 않고 보고한다. 끝나면 작업 브랜치에 로컬 커밋을 남긴다(push하지 않고, 이후 amend하지 않는다).
2. **리팩터링**: 판단을 그 판단이 의존하는 데이터의 주인으로 옮기고, 흐름 코드에 업무 분기를 남기지 않는다. 진단은 `references/smells.md`와 형태별 reference(`backend.md`, `frontend.md`)로 한다. 사례가 필요하면 `*-examples.md`를 읽는다. 옮긴 뒤 `git diff <1단계 커밋> -- <동작 테스트 파일>`에 단언 변경이 없어야 한다.
3. **리뷰**: `to-code-implements-reviewer`를 띄운다. diff, spec 규칙, 레포 규칙 문서만 넘기고 구현 의도와 버린 대안은 넘기지 않는다.
4. **반영**: 지적마다 고치거나 코드 줄을 인용해 반박한다. 고쳤으면 고친 부분만 3단계를 다시 돈다(3↔4 최대 2회, 남은 지적은 보고로).
5. **QA와 보고**: 전체 검사를 기준선과 비교하고 QA 시나리오를 번호대로 밟는다. 보고에는 바뀐 파일, 검사·QA 결과, 적용한 원칙과 그 원칙이 바꾼 결정, spec과 달라진 결정, 확인하지 못한 것을 쓴다.
