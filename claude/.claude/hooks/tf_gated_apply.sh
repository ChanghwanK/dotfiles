#!/bin/bash
# to-infra-implements 게이트 apply. 사용자가 그 행의 apply를 명시했을 때만 쓴다.
# usage: tf_gated_apply.sh <dir> <log_prefix> <expected_addr>...
#   dir           terraform 루트 모듈 디렉터리
#   log_prefix    로그 경로 접두어(<prefix>.plan.log, .apply.log, .post.log)
#   expected_addr 리뷰를 거친 사전 확인 plan의 변경 주소(동작 없이 주소만)
# 순서: plan -out → 변경 주소를 예상 목록과 대조 → 삭제·교체 검사 → apply → apply 직후 plan No changes
# 삭제·교체가 있으면 apply하지 않고 planfile과 사용자가 실행할 명령을 남긴다(훅 tf-apply-guard도 막는다).
# 잠금은 기본으로 켠다. 사용자가 정한 경우에만 TF_GATE_LOCK=false.
# exit: 10 인자·디렉터리, 11 plan 실패, 12 주소 불일치, 13 apply 실패, 14 삭제·교체 있음, 15 사후 plan에 변경 남음
set -uo pipefail

[ $# -ge 3 ] || { echo "usage: $0 <dir> <log_prefix> <expected_addr>..."; exit 10; }
dir=$1; log=$2; shift 2
command -v jq >/dev/null || { echo "jq가 없다"; exit 10; }
case "$log" in /*) ;; *) log="$PWD/$log" ;; esac  # 상대 경로면 cd 전에 절대 경로로 바꿔 로그가 모듈 디렉터리에 생기지 않게 한다
cd "$dir" || exit 10
lock="-lock=${TF_GATE_LOCK:-true}"
planfile="gate-$(date +%Y%m%d%H%M%S).tfplan"

terraform plan "$lock" -input=false -no-color -out="$planfile" > "$log.plan.log" 2>&1 \
  || { echo "PLAN FAILED"; tail -20 "$log.plan.log"; rm -f "$planfile"; exit 11; }

json=$(terraform show -json "$planfile") || { echo "SHOW FAILED"; rm -f "$planfile"; exit 11; }
actual=$(jq -r '.resource_changes[]? | select(.change.actions != ["no-op"] and .change.actions != ["read"]) | .address' <<<"$json" | sort -u)
want=$(printf '%s\n' "$@" | sort -u)
if [ "$actual" != "$want" ]; then
  echo "GATE FAILED: plan의 변경 주소가 예상과 다르다"
  echo "--- actual"; echo "$actual"; echo "--- expected"; echo "$want"
  rm -f "$planfile"; exit 12
fi

deletes=$(jq -r '.resource_changes[]? | select(.change.actions | index("delete")) | "\(.change.actions|join(",")) \(.address)"' <<<"$json")
if [ -n "$deletes" ]; then
  echo "GATE STOP: 삭제·교체가 있어 사용자가 apply한다"
  echo "$deletes"
  echo "사용자 실행 명령: terraform -chdir=$(pwd) apply $planfile"
  exit 14
fi

echo "GATE OK: $(grep '^Plan:' "$log.plan.log")"
terraform apply "$lock" -input=false -no-color "$planfile" > "$log.apply.log" 2>&1 \
  || { echo "APPLY FAILED"; tail -30 "$log.apply.log"; rm -f "$planfile"; exit 13; }
grep -E "^Apply complete" "$log.apply.log"
rm -f "$planfile"

terraform plan "$lock" -input=false -no-color -detailed-exitcode > "$log.post.log" 2>&1; rc=$?
echo "post-plan exit=$rc $(grep -E 'No changes|^Plan:' "$log.post.log")"
[ $rc -eq 0 ] || exit 15
