---
name: git:push
description: |
  어느 git 저장소에서나 쓰는 안전한 push 워크플로우. 원격이 앞서 있으면 rebase로 받은 뒤 push하고, force push는 하지 않는다.
  저장소별 사전 검사가 있으면 함께 돌린다(kubernetes GitOps 레포: yamllint, 배포 영향도, prod 안전 게이트).
  사용 시점: (1) 커밋 완료 후 원격에 push, (2) 새 브랜치를 원격에 올릴 때.
  트리거 키워드: "push", "푸시", "푸시해줘", "/git:push".
model: sonnet
allowed-tools:
  - Bash(git *)
  - Bash(yamllint *)
  - Bash(python3 /Users/changhwan/.claude/skills/git:push/scripts/analyze_push_impact.py *)
  - Read
  - Grep
  - Glob
---

# git:push

커밋된 변경을 원격에 올린다. 공통 흐름은 모든 저장소에 같고, 저장소별 검사는 Step 2에서만 갈린다.

## Step 1: Pre-flight

다음을 **동시에** 실행한다:

```bash
git rev-parse --show-toplevel
git branch --show-current
git rev-parse --abbrev-ref @{upstream} 2>/dev/null || echo "NO_UPSTREAM"
git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || echo "origin/main"
git status --porcelain
```

이어서 원격 상태를 맞추고 push할 커밋을 센다:

```bash
git fetch <remote>
git rev-list --left-right --count @{upstream}...HEAD   # upstream이 있을 때: "<behind> <ahead>"
git log --oneline @{upstream}..HEAD                    # upstream이 없으면 <default-branch>..HEAD
```

- `<remote>`는 upstream의 remote, upstream이 없으면 `origin`이다

**중단 조건:**
- push할 커밋이 없으면 → "push할 커밋이 없습니다." 출력 후 종료
- 현재 브랜치가 기본 브랜치(`main`/`master` 등)이고, 저장소가 PR-first 규칙을 두면(프로젝트 CLAUDE.md·가드레일에 명시, 예: kubernetes 레포) → 사용자가 기본 브랜치 직접 push를 명시했거나 긴급 핫픽스가 아니면 중단하고 PR 흐름(`EnterWorktree` → commit → 브랜치 push → PR)을 안내한다. PR-first 규칙이 없는 개인 저장소에서는 push 요청 자체를 지시로 보고 진행한다

**미커밋 변경:** push를 막지 않는다(커밋된 것만 올라간다). 남은 변경 파일 수만 결과에 알린다. 단, Step 3에서 rebase가 필요하면 그때 처리한다.

## Step 2: 저장소별 사전 검사

저장소 루트를 보고 해당하는 검사만 돌린다. 해당이 없으면 이 Step을 건너뛴다. git `pre-push` 훅은 Step 4에서 git이 자동으로 돌리므로 여기서 따로 실행하지 않는다.

### kubernetes GitOps 레포 (루트에 `.yamllint.yml`과 `src/`가 있고 `src/*/*/infra-k8s-*` 구조)

1. **yamllint**: error가 있으면 내용을 출력하고 중단한다(warning은 CI와 같이 억제)

   ```bash
   yamllint -c .yamllint.yml src/ --no-warnings
   ```

   CI(`ci.yml`)도 yamllint를 돌리지만, 로컬에서 먼저 막으면 push → CI 실패 → 재push 왕복을 줄인다.

**기본 브랜치에 직접 push할 때만** 아래 2~3을 돌린다. ArgoCD는 기본 브랜치(`targetRevision: HEAD`)만 따라가므로 feature 브랜치 push는 배포되지 않고, 그 경우 영향 범위 검토는 PR 리뷰와 `/git:pr`이 맡는다.

2. **배포 영향도 분석**

   ```bash
   git diff --name-status @{upstream}..HEAD | python3 /Users/changhwan/.claude/skills/git:push/scripts/analyze_push_impact.py analyze
   ```

   반환 JSON으로 영향 범위 표를 출력한다:

   ```
   | Sphere | Circle | Environment | Change Type |
   |--------|--------|-------------|-------------|
   | tech | ai-gateway | infra-k8s-prod | chart_version |
   ```

   `src/` 밖 파일만 바뀌었으면 "K8s 배포에 영향 없는 변경입니다." 출력 후 안전 게이트를 건너뛴다.

3. **안전 게이트**: JSON의 `requires_confirmation`이 `true`면 사유를 나열하고 "yes"를 받아야 진행한다. 사유는 `infra-k8s-prod`·`infra-k8s-global` 포함, `infra-k8s-idc`의 prod 또는 클러스터 레벨 변경, 파일 삭제(D), `common/values.yaml` 변경(전 환경 영향)이다

   ```
   다음 사유로 확인이 필요합니다:
   - [PROD] tech/ai-gateway: chart_version
   - [DELETE] src/tech/ai-gateway/infra-k8s-dev/resources/old.yaml
   계속 진행할까요? (yes/no)
   ```

> 다른 저장소에 검사를 붙일 때는 이 Step에 `### <저장소 판별 조건>` 절을 하나 더 둔다. 공통 Step은 고치지 않는다.

## Step 3: 원격 변경 반영

Step 1의 behind 값이 0이면 건너뛴다. upstream이 없는 새 브랜치도 건너뛴다.

behind > 0이면:

- 작업 트리가 깨끗하면 → `git pull --rebase <remote> <branch>`
- 미커밋 변경이 있으면 → rebase가 실패하므로 중단하고 선택지를 보인다: (a) `git pull --rebase --autostash`(stash 복원 시 충돌 가능), (b) 먼저 커밋·정리. 사용자가 고른 뒤 진행한다
- 충돌이 나면 → 충돌 파일을 보여 주고 `git rebase --abort`를 안내한 뒤 중단한다. 충돌을 Claude가 임의로 해결하지 않는다

## Step 4: Push

```bash
# upstream이 있는 경우
git push

# upstream이 없는 경우
git push -u <remote> <current-branch>
```

- `--force`, `--force-with-lease`는 쓰지 않는다. 거부되면(non-fast-forward) Step 3으로 돌아간다. force가 꼭 필요해 보이면 이유를 설명하고 사용자 판단에 맡긴다
- `pre-push` 훅이 실패하면 훅 출력을 그대로 보여 주고 중단한다. `--no-verify`로 우회하지 않는다

## Step 5: 결과 보고

추가 조회 없이 Step 1의 커밋 목록과 push 출력(`<old>..<new>`)으로 보고한다: push한 브랜치, 커밋 범위, 커밋 목록, 남은 미커밋 변경 수.

후속 안내(한 줄):
- kubernetes 레포에서 기본 브랜치에 직접 push한 경우 → 배포가 시작되므로 검증 체크리스트를 출력하고 `/devops:deploy-check`를 제안한다

  ```bash
  git diff --name-status @{upstream}~<pushed_count>..@{upstream} | python3 /Users/changhwan/.claude/skills/git:push/scripts/analyze_push_impact.py verify-plan
  ```

- feature 브랜치에 열린 PR이 없으면(`gh pr view --json state` 실패) → PR 생성을 제안한다(kubernetes 레포는 `/git:pr`)
- 열린 PR이 있으면 → PR URL만 알린다

## 규칙 요약

- force push, `--no-verify` 금지
- 원격이 앞서 있으면 반드시 rebase로 받은 뒤 push
- PR-first 규칙이 있는 저장소의 기본 브랜치에는 명시 요청이나 긴급 핫픽스 때만 push
- 저장소별 검사는 Step 2에만 둔다
