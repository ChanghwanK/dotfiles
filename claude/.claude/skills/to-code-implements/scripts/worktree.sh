#!/usr/bin/env bash
# 작업 트리를 읽기 전용으로 다룬다. 레포의 작업 트리와 index를 바꾸지 않는다(snapshot은 --dir, diff는 --out에만 쓴다).
#
# 사용법 (경로 인자는 레포 루트 기준 상대 경로 또는 레포 안의 절대 경로):
#   worktree.sh status      <repo_path> [--base <ref>] [--exclude <glob>]...
#   worktree.sh diff        <repo_path> [--base <ref>] [--exclude <glob>]... [--out <file>]
#   worktree.sh fingerprint <repo_path> [--base <ref>] [--exclude <glob>]...
#   worktree.sh snapshot    <repo_path> --dir <dir> <file>...   # 동작 테스트와 fixture를 dir에 복사해 잠근다
#   worktree.sh compare     <repo_path> --dir <dir>             # 잠근 파일과 현재를 비교, 다르면 diff를 출력하고 exit 1
#   worktree.sh head        <repo_path>                         # HEAD 커밋 sha
#
# --exclude는 git glob이다. 위치와 상관없이 빼려면 '**/package-lock.json'처럼 쓴다.
#
# --base를 주면 merge-base(base, HEAD) 대비(브랜치 커밋 + 미커밋), 생략하면 HEAD 대비(미커밋만, 경고 출력).
set -euo pipefail
export GIT_OPTIONAL_LOCKS=0

die() { echo "error: $*" >&2; exit 1; }
usage() {
  sed -n '4,10p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
}

[[ $# -ge 2 ]] || usage
cmd=$1
repo_in=$2
shift 2

base="" out="" dir=""
base_given=0
excludes=()
files=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --base)    [[ $# -ge 2 && -n "$2" ]] || die "--base needs a non-empty ref"; base=$2; base_given=1; shift 2 ;;
    --out)     [[ $# -ge 2 && -n "$2" ]] || die "--out needs a file path"; out=$2; shift 2 ;;
    --dir)     [[ $# -ge 2 && -n "$2" ]] || die "--dir needs a directory path"; dir=$2; shift 2 ;;
    --exclude) [[ $# -ge 2 && -n "$2" ]] || die "--exclude needs a glob"; excludes+=("$2"); shift 2 ;;
    --)        shift; files+=("$@"); break ;;
    -*)        die "unknown option: $1" ;;
    *)         files+=("$1"); shift ;;
  esac
done

git -C "$repo_in" rev-parse --is-inside-work-tree >/dev/null 2>&1 || die "not a git work tree: $repo_in"
repo=$(git -C "$repo_in" rev-parse --show-toplevel)   # 하위 디렉터리를 받아도 레포 전체 기준으로 맞춘다
git -C "$repo" rev-parse --verify -q HEAD >/dev/null || die "repository has no commits: $repo"
g() { git -c core.quotePath=false -C "$repo" "$@"; }   # 한글 경로를 이스케이프하지 않는다

# 레포 루트 기준 상대 경로로 정규화한다
relpath() {
  local p=$1 d
  if [[ "$p" == /* ]]; then
    # macOS의 /tmp -> /private/tmp 같은 심볼릭 링크를 풀어 비교한다
    d=$(cd "$(dirname "$p")" 2>/dev/null && pwd -P) || die "path not found: $p"
    p="$d/$(basename "$p")"
    [[ "$p" == "$repo/"* ]] || die "path is outside the repository: $1"
    p=${p#"$repo/"}
  fi
  p=${p#./}
  case "/$p/" in */../*) die "path must not contain '..': $1" ;; esac
  printf '%s' "$p"
}

resolve_from() {
  if [[ $base_given -eq 1 ]]; then
    [[ "$base" != -* ]] || die "invalid base: $base"
    g rev-parse --verify -q "${base}^{commit}" >/dev/null || die "cannot resolve base: $base"
    from=$(g merge-base "$base" HEAD) || die "cannot resolve merge-base of '$base' and HEAD"
  else
    from=HEAD
    echo "warning: no --base given; showing uncommitted changes only" >&2
  fi
}

print_diff() {
  local pathspec=() lsx=() f
  for f in "${excludes[@]+"${excludes[@]}"}"; do
    pathspec+=(":(exclude,glob)$f")
    lsx+=(-x "$f")
  done
  if [[ ${#pathspec[@]} -gt 0 ]]; then
    g diff --no-ext-diff --no-color "$from" -- . "${pathspec[@]}"
  else
    g diff --no-ext-diff --no-color "$from"
  fi
  # untracked 파일 (git diff는 untracked를 보여 주지 않으므로 /dev/null 대비로 출력)
  g ls-files -z --others --exclude-standard "${lsx[@]+"${lsx[@]}"}" | while IFS= read -r -d '' f; do
    if [[ -d "$repo/$f" ]]; then
      local head status
      head=$(git -C "$repo/$f" rev-parse --verify -q HEAD 2>/dev/null || echo none)
      status=$({ git -C "$repo/$f" status --porcelain; git -C "$repo/$f" diff --no-ext-diff --no-color HEAD; } 2>/dev/null | shasum -a 256 | cut -c1-12)
      echo "note: untracked nested repository skipped: $f (head=$head status=$status)"
      continue
    fi
    # --no-index는 차이가 있으면 종료 코드 1을 돌려준다
    (cd "$repo" && git -c core.quotePath=false diff --no-index --no-ext-diff --no-color -- /dev/null "$f") || [[ $? -eq 1 ]]
  done
}

case "$cmd" in
  status)
    resolve_from
    echo "repo: $repo"
    echo "branch: $(g rev-parse --abbrev-ref HEAD)"
    echo "default branch: $(g symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null || echo unknown)"
    echo "base: ${base:-HEAD} ($from)"
    echo "--- changed (tracked, vs base)"
    g diff --no-ext-diff --stat "$from"
    echo "--- untracked"
    g ls-files --others --exclude-standard
    ;;
  diff)
    resolve_from
    if [[ -n "$out" ]]; then
      mkdir -p "$(dirname "$out")"
      print_diff > "$out"
      echo "wrote $out: $(wc -l < "$out" | tr -d ' ') lines, $(grep -c '^diff --git' "$out" || true) files"
    else
      print_diff
    fi
    ;;
  head)
    g rev-parse HEAD
    ;;
  fingerprint)
    resolve_from
    print_diff | shasum -a 256 | cut -d' ' -f1
    ;;
  snapshot)
    [[ -n "$dir" ]] || die "snapshot needs --dir"
    [[ ${#files[@]} -ge 1 ]] || die "snapshot needs at least one file"
    mkdir -p "$dir"
    : > "$dir/.manifest"
    rc=0
    for f in "${files[@]}"; do
      rel=$(relpath "$f")
      if [[ -f "$repo/$rel" ]]; then
        mkdir -p "$dir/files/$(dirname "$rel")"
        cp -p "$repo/$rel" "$dir/files/$rel"
        printf '%s\n' "$rel" >> "$dir/.manifest"
      else
        echo "missing $rel"
        rc=1
      fi
    done
    echo "snapshot: $(wc -l < "$dir/.manifest" | tr -d ' ') files -> $dir"
    exit $rc
    ;;
  compare)
    [[ -n "$dir" && -f "$dir/.manifest" ]] || die "compare needs --dir with a snapshot (.manifest not found)"
    rc=0 same=0 changed=0 missing=0
    while IFS= read -r rel; do
      [[ -n "$rel" ]] || continue
      if [[ ! -f "$repo/$rel" ]]; then
        echo "missing $rel"; missing=$((missing + 1)); rc=1
      elif cmp -s "$dir/files/$rel" "$repo/$rel"; then
        same=$((same + 1))
      else
        changed=$((changed + 1)); rc=1
        git -c core.quotePath=false diff --no-index --no-ext-diff --no-color -- "$dir/files/$rel" "$repo/$rel" || true
      fi
    done < "$dir/.manifest"
    echo "compare: same=$same changed=$changed missing=$missing"
    exit $rc
    ;;
  *)
    usage
    ;;
esac
