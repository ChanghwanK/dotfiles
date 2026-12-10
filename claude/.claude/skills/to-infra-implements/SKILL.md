---
name: to-infra-implements
description: |
  확정된 인프라·대응(CVE, EOL, 만료)·트러블슈팅 해결 설계 Tech Spec을 환경별 단계로 나눠 변경, 사전 확인, 리뷰, PR, 검증 게이트, 관찰까지 진행한다. PR까지만 하고 머지·sync·apply는 사용자가 한다.
  사용 시점: (1) to-tech-spec으로 확정한 인프라 변경 실행, (2) 대응의 임시 차단·근본 조치 적용, (3) 원인 확정 트러블슈팅의 해결 적용, (4) 관찰 뒤 다음 단계 이어 하기.
  트리거 키워드: "인프라 구현", "스펙대로 적용", "대응 적용", "롤아웃 진행", "/to-infra-implements".
  비대상: 원인 미확인 조사(to-tech-spec), 업무 규칙 앱 코드(to-code-implements), 사후 리뷰(/code-review).
allowed-tools:
  - Read
  - Edit
  - Write
  - Glob
  - Grep
  - Agent
  - Skill
  - Bash(bash /Users/changhwan/.claude/skills/to-code-implements/scripts/worktree.sh *)
  - Bash(helm template *)
  - Bash(helm lint *)
  - Bash(kustomize build *)
  - Bash(kubectl diff *)
  - Bash(terraform fmt *)
  - Bash(terraform validate *)
  - Bash(terraform plan *)
  - Bash(yamllint *)
---

# to-infra-implements

흐름: 준비 → 0. 범위와 단계 표 → 1. 변경 작성과 사전 확인 → 2. 리뷰 → 3. PR과 검증 → 4. 종료와 보고.

단계 표의 한 행(환경 하나, 변경 하나)씩 1~3을 돈다. 관찰 기간이 있으면 세션을 끝내고 다음 세션에서 상태 파일로 이어 한다. 이 스킬은 순서·산출물·확인 게이트만 정하고, 인프라 판단 기준의 정본은 `~/.claude/docs/devops-work.md`, 검증 항목 기준은 `~/.claude/skills/to-tech-spec/assets/spec-format.md`의 "구현: 다룰 내용" 공통 항목이다.

## 하지 않는 것 (PR까지만)

- `kubectl apply·edit·delete·scale·rollout`, `helm install·upgrade·rollback`, `terraform apply·destroy·import·state`, `argocd app sync`, 콘솔 변경을 실행하지 않는다.
- PR 머지, ArgoCD sync, Terraform apply, 콘솔·CLI 선적용, 롤백 실행은 사용자가 한다. Claude는 실행할 명령과 확인 방법을 보이고, 사용자가 실행했다고 알려 주면 검증으로 넘어간다.
- 검증의 조회(`kubectl get·describe·logs`, PromQL, Loki, AWS describe)는 한다. 조회 명령에는 반드시 `--context`를 명시한다(`~/.claude/docs/kubectl-contexts.md`).

## 구성

| 파일 | 언제 |
|------|------|
| `/Users/changhwan/.claude/skills/to-infra-implements/assets/state-template.md` | 상태 파일을 새로 만들 때 복사 |
| 에이전트 `to-infra-implements-reviewer` | 2단계. `~/.claude/agents/`의 전용 정의이고 도구가 Read·Grep·Glob뿐이다. 세션 시작 때 로드되므로 목록에 없으면 새 세션이 필요하다고 알린다 |
| `/Users/changhwan/.claude/skills/to-code-implements/scripts/worktree.sh` | diff·fingerprint·head. 사용법과 오류 처리는 to-code-implements SKILL.md "작업 트리 스크립트"와 같다. `snapshot`·`compare`는 쓰지 않는다 |

상태 파일: `<스펙 실행 폴더>/infra-state.md`. 스펙 없이 시작하면 `~/.claude/implement-runs/<YYYY-MM-DD>-<slug>/infra-state.md`. 이 문서에서 `<state_dir>`은 상태 파일이 있는 폴더다. 레포 안에는 만들지 않는다.

## 워크플로우

### 준비

1. 스펙을 찾는다. 사용자가 준 경로, Artifact 링크면 대응하는 `~/.claude/tech-spec-runs/*/spec.md`, 없으면 slug·제목이 맞는 후보를 보이고 고르게 한다. 찾으면 어느 문서를 쓸지 한 줄로 확인한다.
2. 유형을 판정한다: 인프라, 대응(`## 대응 방안`, `## 적용과 검증` 섹션이 있음), 트러블슈팅. 트러블슈팅은 H1 아래 `단계:` 줄을 본다.
   - `조사 중`이거나 핵심 문제가 `(원인 미확인)`이면 실행할 변경이 없으므로 멈춘다. 새 스펙이 아니라 같은 스펙을 보강하는 것이므로, 안내에 스펙 실행 폴더의 절대 경로를 넣는다: "`/to-tech-spec <실행 폴더>/spec.md` 로 재개해 원인 규명을 이어 가고, 원인이 확정돼 `단계: 해결 설계 중`이 되면 다시 부른다". 상태 파일은 만들지 않는다.
   - 해결 방향이 "구조 변경이라 별도 스펙"으로 링크돼 있으면 그 스펙으로 시작한다.
3. 상태 파일을 찾는다. 있으면 이어 하기다.
   - 단계 표에서 첫 미완료 행과 그 행의 상태(작성 중, PR 열림, 적용 대기, 관찰 중)를 읽는다.
   - 관찰 중이면 "다음 확인 시각"과 지금을 비교한다. 지나지 않았으면 남은 시간을 알리고, 그래도 지금 확인할지 묻는다.
   - 없으면 `assets/state-template.md`를 복사해 만든다.
4. 레포와 브랜치를 정한다.
   - `worktree.sh status <repo_path>`로 기본 브랜치와 현재 브랜치를 본다. 기본 브랜치면 사용자에게 확인한 뒤 `EnterWorktree`로 작업 트리를 만든다(Worktree-first).
   - base는 기본 브랜치다. 앞 단계의 PR이 아직 머지되지 않았으면 머지를 기다릴지, 그 브랜치 위에 쌓을지 묻는다.
5. 정본과 레포 문서를 읽는다: `~/.claude/docs/devops-work.md` 전체, 레포의 `CLAUDE.md`·`AGENTS.md`·`README`, 비슷한 기존 변경 하나(같은 차트의 다른 환경 values, 같은 모듈의 다른 리소스).
6. 대상마다 적용 방식과 사전 확인 명령을 정한다.

   | 적용 방식 | 언제 (devops-work "영역별 판단 기준") | 사전 확인 |
   |-----------|------------------|-----------|
   | GitOps PR | k8s 매니페스트, Helm values, kustomize | `helm template`·`kustomize build` 렌더 diff, `kubectl diff --context <ctx>`(접근 가능할 때), `yamllint` |
   | Terraform PR | IAM·SQS·EventBridge·OIDC 등 AWS 제어면 | `terraform fmt -check`, `terraform validate`, `terraform plan` |
   | 선적용 후 code-only PR | EKS `cluster_version`, 관리형 addon | 사용자가 실행할 CLI 명령과 사전 조회, 이후 `terraform plan`이 no-op인지 |

   `terraform plan`과 `kubectl diff`가 prod 상태나 자격 증명을 쓰면 처음 실행 전에 한 번 묻고 답을 상태 파일에 적는다.
7. diff에서 뺄 경로(lock 파일, 렌더 산출물)를 기록한다.

### 0. 범위와 단계 표

1. 스펙에서 항목을 가져와 상태 파일 "0단계"에 출처(문서 경로와 절)와 함께 채운다.

   | 항목 | 인프라·트러블슈팅 스펙 | 대응 스펙 |
   |------|------|------|
   | 변경 파일 지도 | 구현 "변경 파일 지도", 트러블슈팅 구현 "바뀌는 것" | 대응 방안 H3 (파일 단위가 없으면 직접 채움) |
   | 적용 순서 | 구현 "작업 순서", "롤아웃" | 적용과 검증 |
   | 단계별 통과 기준과 관찰 기간 | 구현 "검증", "롤아웃" | 적용과 검증 |
   | 롤백 방법과 걸리는 시간, Blast radius | 구현 "롤아웃" | 적용과 검증 |
   | 완료 기준 | 목표 및 성공 기준 | 목표 및 완료 기준 |
   | 종료 조건 | 없으면 "완료 기준 충족" | 종료 조건 |
   | 알럿·runbook (stg·prod) | 구현 "운영" | 적용과 검증, 종료 조건 |

2. 단계 표 초안을 만든다.

   ```
   | 단계 | 환경 | 변경 | 적용 방식 | 통과 기준 (완료 기준 번호) | 관찰 기간 | 롤백 트리거 |
   ```

   - 환경마다 행을 나눈다. 세 환경을 한 행에 넣으면 한 PR로 동시 배포된다(devops-work).
   - 대응은 임시 차단과 근본 조치를 다른 행으로 둔다. 사용자가 급하다고 하면 임시 차단 행만 확정하고 1단계로 간다(나머지 행은 `(미정)`).
   - 통과 기준은 완료 기준·KR 단위로 쓴다. 리소스 생성, sync, Pod Ready 같은 배포 확인은 통과 기준으로 두지 않는다.
   - 롤백 트리거는 측정값과 임계값으로 쓴다(예: `5xx 비율 > 1% 5분 지속`).
3. 승인 게이트:
   - 출처와 상관없이 항목별 확인: 되돌릴 수 없는 변경(리소스 삭제·교체, 데이터 손실, 버전 다운그레이드 불가), prod 행, 선적용 행.
   - 승인 대상: 스펙에 없는 항목, 스펙과 달라진 항목, `(미정)` 항목, `(채택: 사용자 선택, ...)` 표시가 없는 결정, 스펙 실행 폴더 `adjudication.md`에서 보류인 지적과 맞닿은 항목, 직접 만든 단계 표.
   - 나머지가 모두 사용자 채택 표시가 있는 스펙에서 왔으면 단계 표와 요약만 보이고 1단계로 간다.
4. 상태 파일 "0단계"와 "단계 표"를 채운다.

### 1. 변경 작성과 사전 확인

단계 표의 첫 미완료 행만 다룬다.

1. 그 행의 변경을 쓴다. 기존 파일의 관용(키 순서, 주석, 환경별 파일 배치)을 따른다. prod 매니페스트에서는 prod 체크리스트(affinity, PDB 등)를 사용자가 빼라고 명시하지 않는 한 빼지 않는다.
2. 변경 파일 지도 밖의 파일을 고쳐야 하면 멈추고 묻는다.
3. 준비 6의 사전 확인을 돌리고 출력 전문을 `<state_dir>/stage<번호>-precheck.txt`에 저장한다.
   - 렌더 diff나 plan에 이 행의 변경 외의 차이(드리프트, 다른 사람의 미적용 변경)가 있으면 멈추고 보인다.
   - plan에 destroy·replace가 있는데 단계 표에 되돌릴 수 없는 변경으로 승인되지 않았으면 멈추고 묻는다.
   - 사전 확인이 실패하면 같은 원인으로 3회 고쳐도 남을 때 멈추고 출력 그대로 보고한다. 접근 권한이 없어 돌리지 못하면 "사전 확인 미실행"으로 기록한다.
4. 상태 파일 "1단계"에 바뀐 파일, 사전 확인 결과 요약(add·change·destroy 수, 렌더 diff 줄 수)을 채우고 질문 없이 2단계로 간다.

### 2. 리뷰

1. 리뷰 입력을 만든다.
   - `worktree.sh diff <repo_path> --base <base> --exclude <뺄 경로>... --out <state_dir>/review-<단계>-<회차>.diff`. 출력된 줄 수와 파일 수를 기록한다.
   - `worktree.sh fingerprint`(같은 인자)와 `worktree.sh head`를 기록한다.
2. `subagent_type: "to-infra-implements-reviewer"`로 띄운다. 입력값:
   - `repo_path`, `diff_file`(경로와 `wrote ...: N lines, M files` 출력), `base`, `skipped_paths`
   - `stage_row`(이번 행), `stage_table`(전체 단계 표), `env`, `apply_mode`
   - `file_map`(변경 파일 지도), `precheck_file`(사전 확인 출력 경로, 미실행이면 그 사유)
   - `blast_radius`, `rollback`(방법과 걸리는 시간), `irreversible`(승인된 되돌릴 수 없는 변경 목록, 없으면 "없음")
   - `completion_criteria`(완료 기준), `ops_items`(알럿·runbook 항목, dev면 "해당 없음")
   - `repo_docs`(준비 5에서 읽은 레포 문서 경로와 줄 범위)
   - 작성 중의 고민, 버린 대안, 결정 이유는 넘기지 않는다.
3. 결과를 검증한다.
   - 응답 전문을 `<state_dir>/review-<단계>-<회차>.md`로 저장하고 지적마다 상태 파일 "지적별 처리"에 행을 만든다.
   - "검토 불가"거나 diff 줄 수가 다르거나 형식이 깨졌으면 원인을 고쳐 한 번 다시 부른다. 그래도 안 되면 "리뷰 미실행"으로 기록하고 3단계 게이트에서 알린다.
   - fingerprint와 HEAD를 다시 재서 리뷰 중에 작업 트리가 바뀌지 않았는지 본다.
4. 지적마다 근거 줄을 직접 열어 확인한다. 맞으면 고치고 1단계 3의 사전 확인을 다시 돌린다. 반박은 그 줄에서 문제가 일어나지 않는 이유를 줄 인용으로 쓴다. 고쳤으면 리뷰를 한 번 더 한다. 리뷰는 단계당 최대 2회이고, 두 번째 리뷰 뒤에 고친 것은 "리뷰 미검증"으로 기록한다.

### 3. PR과 검증

1. PR 전 게이트. 아래를 보이고 확인을 받는다. prod 행은 0단계에서 승인됐어도 여기서 다시 묻는다.
   - 환경, 변경 요약, 사전 확인 결과(add·change·destroy 수), 리뷰 판정과 미해결 지적
   - Blast radius, 롤백 방법과 걸리는 시간, 롤백 트리거
2. PR을 만든다: `git:commit` → `git:push` → `git:pr` 스킬 순서. PR 본문의 영향 범위 절에 Blast radius, 롤백, stg·prod면 알럿·runbook 점검 결과를 넣는다. PR 링크를 상태 파일에 적고 행 상태를 "PR 열림"으로 바꾼다.
3. 적용은 사용자가 한다. 사용자가 할 일을 한 번에 보인다: PR 머지, sync 또는 `terraform apply`, 선적용 행이면 실행할 CLI 명령 전문. 행 상태를 "적용 대기"로 두고, 사용자가 적용했다고 알려 주면 4로 간다. 이 세션에서 기다리지 않아도 되며 다음 세션에서 이어 할 수 있다.
4. 검증한다. 통과 기준마다 스펙의 검증 명령(조회만)을 돌리고 측정값, 조회 시각, 조회 범위를 상태 파일에 적는다. 판정:
   - **통과, 관찰 기간 없음**: 행을 완료로 표시하고 다음 행의 1단계로 간다.
   - **통과, 관찰 기간 있음**: 행 상태를 "관찰 중"으로, "다음 확인 시각"을 적는다. 다음 세션에서 같은 명령으로 다시 재서 통과면 완료로 표시한다. 관찰 기간 동안 무엇을 볼지(대시보드, 알럿)를 사용자에게 한 줄로 알린다.
   - **롤백 트리거 충족**: 측정값과 롤백 방법, 실행할 명령을 보이고 사용자에게 롤백을 요청한다. 원인은 `(원인 미확인)`으로 기록하고 이 행에서 멈춘다. 다시 시작하려면 원인과 수정안을 스펙에 반영해야 한다고 알린다.
   - **판정 불가**(지표 없음, 접근 불가, 표본 부족): "미확인"으로 기록하고 계속할지 묻는다. 통과로 처리하지 않는다.
5. 1단계에서 이번 범위 밖의 기존 문제(드리프트, 다른 환경의 잘못된 설정)를 찾았으면 고치지 않고 상태 파일 "범위 밖 발견"에 적는다.

### 4. 종료와 보고

모든 행이 완료되거나, 사용자가 멈추거나, 롤백으로 멈췄을 때 한다.

1. 완료 기준을 항목별로 판정한다(충족, 미충족, 미확인과 근거 측정값). KR이 있으면 결과값을 적는다.
2. 대응 유형이면 종료 조건을 확인한다.
   - 근본 조치 반영 여부를 스펙의 방법으로 측정한다.
   - 임시 차단을 유지할지 제거할지는 사용자가 정한다. 제거하면 단계 표에 새 행으로 더해 1~3단계를 다시 거친다.
3. 상태 파일 "4단계"를 채우고 보고한다.
   - 유형, 상태 파일 경로, 단계 표(행별 PR 링크와 판정)
   - 완료 기준 판정, KR 결과값, 종료 조건 판정
   - 리뷰 판정과 처리(고친 것, 반박한 것과 근거, 남긴 것)
   - spec에 옮길 이슈: 설계가 뒤집힌 곳, 단계 표가 스펙과 달라진 곳, 트러블슈팅이면 `단계: 적용 완료`로 갱신할 항목(구현 "적용 결과", 검증 "판정 결과", Goals "KR 결과값"). 반영은 `/to-tech-spec <실행 폴더>/spec.md`로 같은 스펙을 재개해서 한다고 경로와 함께 안내한다
   - 범위 밖 발견
   - 미확인 항목: 사전 확인 미실행, 리뷰 미실행·미검증 수정, 판정 불가 기준, 관찰 기간을 채우지 못한 행
   - 남은 일: 다음 행과 시작 가능 시각, 사용자가 할 일(머지, apply, 롤백)

## 주의사항

- 요청 범위 밖의 설정은 더 나아 보여도 고치지 않고 "범위 밖 발견"에 적는다(Surgical Changes).
- 행 하나가 완료돼야 다음 행으로 간다. dev 관찰이 끝나기 전에 prod PR을 만들자는 요청이 오면 단계 표의 관찰 기간을 줄이는 결정으로 다루고, 위험을 적은 뒤 사용자가 정하면 따른다.
- 완료 판정은 PR 머지나 sync가 아니라 통과 기준의 측정값으로 한다.
