---
name: to-infra-implements
description: |
  확정된 인프라·대응(CVE, EOL, 만료)·트러블슈팅 해결 설계 Tech Spec을 환경별 단계로 나눠 변경, 사전 확인, 리뷰, 적용, PR, 검증 게이트, 관찰까지 진행한다. 머지·sync는 사용자가 한다. terraform apply는 사용자가 명시하면 게이트 스크립트로 Claude가 하고, 삭제·교체가 있는 plan은 훅이 막아 사용자가 한다. Notion URL을 받았거나 run.json이 final: notion이면 Notion만 스펙이고 spec.md는 읽기 전용 참고 자료다. 아니면 실행 폴더의 spec.md가 스펙이다(Notion에는 쓰지 않는다).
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
  - Bash(git diff *)
  - Bash(helm template *)
  - Bash(helm lint *)
  - Bash(kustomize build *)
  - Bash(kubectl diff *)
  - Bash(terraform fmt *)
  - Bash(terraform validate *)
  - Bash(terraform plan *)
  - Bash(terraform show *)
  - Bash(terraform init *)
  - Bash(/Users/changhwan/.claude/skills/to-infra-implements/assets/gated_apply.sh *)
  - Bash(python3 /Users/changhwan/.claude/skills/to-tech-spec/scripts/spec_tool.py set-final *)
  - Bash(yamllint *)
  - mcp__claude_ai_Notion__notion-fetch
---

# to-infra-implements

흐름: 준비 → 1. 변경과 사전 확인 → 2. 리뷰 → 3. 적용, PR, 검증 → 4. 종료. 스펙의 단계 표를 한 행(환경 하나, 변경 하나)씩 1~3으로 진행하고, 관찰 기간이 있으면 세션을 끝내고 다음 세션에서 이어 한다.

인프라 판단 기준의 정본은 `~/.claude/docs/devops-work.md`, 단계 표와 검증 항목의 형식은 `~/.claude/skills/to-tech-spec/assets/spec-format.md` "구현: 다룰 내용"이다.

## 하지 않는 것과 apply 예외

- `kubectl apply·edit·delete·scale·rollout`, `helm install·upgrade·rollback`, `terraform destroy·import·state`, `argocd app sync`, `atlantis apply`, 콘솔 변경을 실행하지 않는다. 머지, sync, 선적용, 롤백은 사용자가 한다. Claude는 실행할 명령을 보이고, 사용자가 했다고 알려 주면 검증으로 넘어간다.
- `terraform apply`는 사용자가 그 행에 대해 명시할 때만 `/Users/changhwan/.claude/skills/to-infra-implements/assets/gated_apply.sh <dir> <log_prefix> <예상 주소>...`로 한다. 예상 주소는 리뷰를 거친 사전 확인 plan의 변경 주소다. 스크립트는 plan -out, 변경 주소 대조, 삭제·교체 검사, apply, apply 직후 plan No changes 확인까지 한다. 삭제·교체가 있으면 스크립트가 apply하지 않고 planfile과 사용자가 실행할 명령을 남긴다(훅 `~/.claude/hooks/tf-apply-guard.sh`도 막는다). 잠금은 기본으로 켜고, 사용자가 정할 때만 `TF_GATE_LOCK=false`로 끈다.
- 훅은 명령 문자열 검사라 변수 치환, eval, python subprocess 같은 우회는 못 막는다. 그 우회를 쓰지 않는다.
- 검증 조회(`kubectl get·describe·logs`, PromQL, Loki, AWS describe, Logs Insights)는 한다. 조회 명령에는 반드시 `--context`를 명시한다(`~/.claude/docs/kubectl-contexts.md`).

## 파일

- 상태 파일: `<스펙 실행 폴더>/infra-state.md`. 새로 만들 때 `/Users/changhwan/.claude/skills/to-infra-implements/assets/state-template.md`를 복사한다. 이 문서에서 `<state_dir>`은 그 폴더다.
- 스펙: 위치는 준비 1에서 한 번 정하고 상태 파일 "스펙" 줄에 모드와 함께 적는다. 스펙은 한 곳뿐이다.
  - spec.md 모드: 사실 기록(단계 표, 적용 결과, 검증 판정, 실행 중 새로 쓴 검증 명령)은 이 스킬이 `spec.md`에 직접 쓰고 `python3 ~/.claude/skills/to-tech-spec/scripts/spec_tool.py render <실행 폴더>`로 HTML을 갱신한다. 설계가 바뀌어야 하면 직접 고치지 않고 `/to-tech-spec <실행 폴더>/spec.md`로 재개하라고 안내한다.
  - Notion 모드: Notion이 유일한 최종본이다. 읽기만 하고 Notion에는 쓰지 않는다. `spec.md`는 초안이라 고치지 않고 render하지 않으며, 리소스 ID, 블록 이름, CLI 명령, 검증 명령을 읽는 참고 자료로만 쓴다. 사실 기록은 모두 상태 파일에 쓴다. 설계가 바뀌어야 하면 사용자가 Notion에서 고치도록 안내하고, 고쳤다고 하면 다시 읽는다.
- 리뷰 에이전트 `to-infra-implements-reviewer`: 세션 시작 때 로드되므로 목록에 없으면 새 세션이 필요하다고 알린다.

## 준비

1. 스펙을 찾는다. 사용자가 준 경로, 없으면 `~/.claude/tech-spec-runs/` 안에서 slug·제목이 맞는 후보를 보이고 고르게 한다.
   - 모드를 정한다. Notion URL을 받았거나 실행 폴더 `run.json`의 `final`이 `notion`이면 Notion 모드다(URL을 받지 않았으면 `run.json`의 `notion_url`을 쓴다). 둘 다 아니면 spec.md 모드다. 정한 모드를 사용자에게 한 줄로 알린다.
   - Notion URL을 받았는데 `run.json`의 `final`이 `notion`이 아니면 `python3 /Users/changhwan/.claude/skills/to-tech-spec/scripts/spec_tool.py set-final <실행 폴더> --notion <URL>`로 기록한다. spec.md에 초안 배너가 붙고, 다음 세션과 to-tech-spec 재개도 Notion 모드로 본다.
   - Notion 모드면 `notion-fetch`로 읽는다. 실행 폴더를 받지 못했으면 Notion 제목으로 `tech-spec-runs/` 후보를 찾아 고르게 하고, 없으면 Notion만으로 진행한다.
   - Notion 모드의 단계 표는 상태 파일에 만든다(4). 결정(대상 리소스, 접근 방식, 순서, 남기는 것, 관찰 기간, 롤백 방법)은 Notion만 따른다. Notion에 없는 실행 정보(단계 행 분할, 변경 파일 지도, Blast radius, 롤백 시간, 검증 명령)만 `spec.md`에서 가져와 상태 파일 "Notion에 없어 초안에서 가져온 결정"에 적고 사용자에게 한 번 확인받는다. `spec.md`가 Notion과 다른 결정을 담고 있으면 가져오지 않는다. 설계 판단 자체가 바뀌어야 하면(새 대안, 위험 크기 변화) 멈추고 사용자가 Notion을 고치도록 안내한다
   - 이어 하기(3)에서 Notion 모드면 Notion을 다시 읽어, 마지막으로 읽은 뒤 바뀐 결정이 단계 표의 남은 행에 걸리는지 본다
2. 트러블슈팅이 `단계: 조사 중`이거나 핵심 문제가 `(원인 미확인)`이면 실행할 변경이 없으므로 멈추고, "`/to-tech-spec <실행 폴더>/spec.md`로 재개해 원인 규명을 이어 가고, `단계: 해결 설계 중`이 되면 다시 부른다"고 절대 경로와 함께 안내한다.
3. 상태 파일이 있으면 이어 하기다. 첫 미완료 행과 상태(작성 중, PR 열림, 적용 대기, 관찰 중)를 읽는다. 관찰 중이면 다시 재기 전에, 남은 기간에 `관찰로 잡는 신호`가 아직 생길 수 있는지 먼저 본다. 이미 주기가 지났거나 생길 신호가 없으면 관찰을 끝내자고 제안한다. 남아 있으면 다음 확인 시각까지 남은 시간을 알리고 지금 확인할지 묻는다.
   - 상태 파일이 없는데 스펙의 적용 결과나 Todo에 이미 적용된 행이 있으면 그것으로 행 상태를 채워 만든다(Notion 모드면 Notion의 것만 본다).
4. 스펙에 단계 표가 없으면(이전 형식이거나 Notion 모드) spec-format "단계 표" 형식으로 초안을 만들어 확인받고, spec.md 모드면 스펙에, Notion 모드면 상태 파일에 넣는다. `(미정)` 항목과 사용자 채택 표시가 없는 결정이 행에 걸리면 이때 묻는다. 스펙의 관찰 기간에 `관찰로 잡는 신호`·`관찰 뒤 결정` 칸이 없으면 두 칸을 채운 초안을 보이고, 채울 수 없는 행은 0으로 바꾸자고 제안한다.
5. 레포 작업: 기본 브랜치면 확인 뒤 `EnterWorktree`로 작업 트리를 만든다. 앞 행의 PR이 머지되지 않았으면 기다릴지 그 위에 쌓을지 묻는다. `devops-work.md`와 레포의 `CLAUDE.md`·`README`, 비슷한 기존 변경 하나를 읽는다.
6. 대상마다 적용 방식과 사전 확인을 정한다. `terraform plan`·`kubectl diff`가 prod 자격 증명을 쓰면 처음 한 번 묻는다.

   | 적용 방식 | 언제 | 사전 확인 |
   |-----------|------|-----------|
   | GitOps PR | k8s 매니페스트, Helm values, kustomize | 렌더 diff(`helm template`·`kustomize build`), `kubectl diff`, `yamllint` |
   | Terraform (apply 후 PR) | IAM·SQS·EventBridge·OIDC 등 AWS 제어면. 레포 CLAUDE.md가 apply-before-merge면(riiid/terraform) 이 순서를 따른다 | `terraform fmt -check`, `validate`, `plan` |
   | 선적용 후 code-only PR | EKS `cluster_version`, 관리형 addon | 사용자가 실행할 CLI 명령, 이후 `terraform plan`이 no-op인지 |

## 1. 변경과 사전 확인

1. 첫 미완료 행의 변경을 쓴다. 기존 파일의 관용을 따르고, prod 매니페스트의 prod 체크리스트(affinity, PDB 등)는 사용자가 빼라고 하지 않는 한 빼지 않는다. 스펙의 변경 파일 지도 밖을 고쳐야 하면 멈추고 묻는다.
2. 사전 확인을 돌리고 결과 요약(add·change·destroy 수, 렌더 diff 줄 수)을 상태 파일에 적는다. 다음이면 멈추고 보인다:
   - 이 행의 변경 외의 차이(드리프트, 다른 사람의 미적용 변경)
   - 단계 표에서 승인되지 않은 destroy·replace
   - 같은 원인으로 3회 고쳐도 남는 실패. 권한이 없어 못 돌리면 "사전 확인 미실행"으로 적는다
3. 실행 중 어떤 구성 요소가 이번 변경의 경로 밖으로 확인되면(예: 클라이언트가 바뀌는 리소스를 거치지 않음) 그 구성 요소를 통과 기준과 롤백 트리거에서 빼고, 상태 파일 단계 표와 "실행 중 확인한 사실"에 근거를 적는다. 그 구성 요소의 이상은 "범위 밖 발견"에 적는다.

## 2. 리뷰

같은 변경을 env만 바꿔 넣는 행은 첫 행에서만 리뷰하고, 이후 행은 첫 행과 diff가 env 이름 외에 같은지만 확인한다. 다르면 그 행도 리뷰한다.

1. `git -C <repo_path> diff $(git -C <repo_path> merge-base <base> HEAD) > <state_dir>/review-<단계>.diff`로 diff를 만들고 줄 수·파일 수를 센다.
2. `subagent_type: "to-infra-implements-reviewer"`로 띄운다. 입력값: `repo_path`, `diff_file`(경로, 줄 수·파일 수), `base`, `stage_row`(경로 밖으로 확인돼 뺀 구성 요소를 반영한 행), `excluded`(뺀 구성 요소와 근거, 없으면 "없음"), `stage_table`, `env`, `apply_mode`, `file_map`, `precheck`(1단계 요약, 미실행이면 사유), `blast_radius`, `rollback`, `irreversible`(승인된 되돌릴 수 없는 변경, 없으면 "없음"), `ops_items`(stg·prod의 알럿·runbook, dev면 "해당 없음"), `repo_docs`. 작성 중의 고민과 결정 이유는 넘기지 않는다.
3. 지적마다 근거 줄을 직접 열어 확인한다. 맞으면 고치고 사전 확인을 다시 돌린다. 반박은 줄 인용으로 쓴다. 고쳤으면 한 번 더 리뷰한다(최대 2회). 판정과 처리를 상태 파일에 한 줄로 적는다.

## 3. 적용, PR, 검증

1. 적용 전 게이트: 환경, 변경 요약, 사전 확인 결과, 리뷰 판정과 남은 지적, Blast radius, 롤백 방법과 걸리는 시간, 롤백 트리거를 보이고 확인을 받는다.
2. 적용 방식별 순서. PR은 `git:commit` → `git:push` → `git:pr`로 만들고, 본문에 Blast radius, 롤백, stg·prod면 알럿·runbook을 넣는다.
   - GitOps PR: PR을 만들고 행 상태를 "PR 열림"으로 둔다. 사용자가 머지하고 sync한다
   - Terraform(apply 후 PR): commit·push → apply(사용자가 명시하면 `gated_apply.sh`, 아니면 사용자에게 명령 전문을 보이고 "적용 대기") → apply 직후 plan No changes 확인 → PR → 사용자가 머지한다. 머지 전에 apply가 끝나 있어야 한다(레포 `adr-apply-before-merge`)
   - 선적용 후 code-only PR: 사용자가 CLI를 실행 → plan no-op 확인 → PR
3. 사용자가 할 일(머지, sync, apply, 선적용 명령 전문)을 한 번에 보이고 행 상태를 "적용 대기"로 둔다. 적용했다고 알려 주거나 스크립트가 통과하면 4로 간다.
4. 통과 기준마다 스펙의 검증 명령을 돌리고 측정값, 조회 시각, 범위를 상태 파일 "검증 기록"에 적는다. 스펙에 그대로 돌릴 명령이 없어 새로 썼으면 spec.md 모드는 그 명령을 스펙 검증 절에 옮기고, Notion 모드는 상태 파일 검증 기록에만 둔다.
   - 통과: 관찰 기간이 0이면 완료로 표시하고 다음 행으로 간다. 있으면 "관찰 중"과 다음 확인 시각을 적고, 그 시각에 `관찰로 잡는 신호`만 다시 재서 완료로 표시한다. 알럿이 담당하는 신호는 다시 재지 않는다.
   - 롤백 트리거 충족: 측정값과 롤백 명령을 보이고 사용자에게 롤백을 요청한 뒤 이 행에서 멈춘다.
   - 판정 불가(지표 없음, 접근 불가, 표본 부족): "미확인"으로 적고 계속할지 묻는다. 통과로 처리하지 않는다.

## 4. 종료

모든 행이 완료되거나, 사용자가 멈추거나, 롤백으로 멈췄을 때 한다.

1. 완료 기준을 항목별로 판정하고(충족, 미충족, 미확인과 측정값) spec.md 모드면 스펙의 적용 결과에, Notion 모드면 상태 파일 "완료 기준 판정"에 적는다. 대응 유형이면 종료 조건(근본 조치 반영 확인, 임시 차단 유지·제거)도 판정한다. 제거하기로 하면 단계 표에 새 행으로 더한다.
2. 보고: 행별 PR과 판정, 완료 기준 판정, 미확인 항목(사전 확인 미실행, 리뷰 미실행, 판정 불가, 관찰을 채우지 못한 행), 범위 밖 발견, 남은 일(다음 행과 시작 가능 시각, 사용자가 할 일). Notion 모드면 Notion에 옮길 만한 판정(완료 기준, 설계가 뒤집힌 곳)을 묶어 보이고 옮기는 것은 사용자에게 맡긴다. spec.md 모드에서 설계가 뒤집힌 곳이 있으면 to-tech-spec 재개를 경로와 함께 안내한다.

## 주의사항

- 범위 밖의 문제(드리프트, 다른 환경의 잘못된 설정)는 고치지 않고 상태 파일 "범위 밖 발견"에 적는다(Surgical Changes).
- 행 하나가 완료돼야 다음 행으로 간다. 관찰을 줄이자는 요청(다음 행으로 먼저 가자는 요청 포함)에는 남은 기간에 잡을 신호와 그것을 놓치면 생기는 일을 답한다. 그런 신호가 없으면 바로 따른다.
- 완료 판정은 머지나 sync가 아니라 통과 기준의 측정값으로 한다.
