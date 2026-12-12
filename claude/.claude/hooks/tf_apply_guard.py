#!/usr/bin/env python3
"""PreToolUse(Bash) 훅: Claude가 리소스를 삭제하는 terraform apply를 실행하지 못하게 막는다.

진입점은 tf-apply-guard.sh(settings.json 등록). 삭제는 되돌릴 수 없어 사람이 직접 실행한다.
삭제가 없는 apply는 to-infra-implements의 게이트 스크립트로 Claude가 할 수 있다.

차단 (exit 2, stderr에 사유):
- terraform destroy, terraform apply -destroy, TF_CLI_ARGS*에 destroy를 넣은 실행
- planfile 인자가 없는 terraform apply
- planfile의 `terraform show -json`에서 resource_changes[].change.actions가 "delete"를 포함하는 apply
  (replace도 delete를 포함한다). 주소 목록을 stderr에 쓴다. plan을 읽지 못하면 차단한다(fail-closed)
- gh 명령의 인자나 --body-file 내용에 "atlantis apply"가 있는 경우
- 실행하는 .sh(bash X.sh, ./X.sh, source X.sh) 안에 terraform apply·destroy나 atlantis apply가 있는 경우.
  공식 게이트 스크립트(GATE_SCRIPT)는 예외이고, 그 스크립트가 apply 직전에 같은 삭제 검사를 한다
- bash/sh/zsh -c '...'와 $(...)는 안쪽 문자열을 다시 판정한다

통과: 삭제 0건인 planfile apply, forget(removed 블록), 커밋 메시지·heredoc·echo 인자 속 문구.

디렉터리: terraform -chdir=, 같은 명령의 앞선 cd·pushd, 없으면 훅 입력의 cwd 순.
한계: 문자열 검사라 변수 치환($CMD), eval, alias, python·make 등 다른 프로세스를 거친 실행은 못 막는다.
토큰 분할·heredoc 제외는 scripts/guard-aws-delete.py와 같은 방식이다(2026-09-29 문자열 grep 오탐 사례).
"""
import json
import os
import re
import shlex
import subprocess
import sys

GATE_SCRIPT = os.path.realpath(os.path.expanduser(
    "~/.claude/skills/to-infra-implements/assets/gated_apply.sh"))
SHOW_TIMEOUT_SEC = 50  # 훅 timeout 60 안에서 끝나야 한다

COMMAND_SEPARATORS = {";", "&&", "||", "|", "&", "|&", ";;", "(", ")", "{", "}"}
COMMAND_WRAPPERS = {"sudo", "env", "time", "command", "exec", "nohup", "xargs", "watch",
                    "timeout", "nice", "aws-vault", "caffeinate"}
SHELLS = {"bash", "sh", "zsh"}
# terraform apply 플래그 중 값을 다음 토큰으로 받을 수 있는 것(-var x=y 형태)
TF_VALUE_FLAGS = {"-var", "-var-file", "-target", "-replace", "-parallelism", "-state",
                  "-state-out", "-backup", "-lock-timeout", "-exclude"}
HEREDOC_START = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
COMMAND_SUBSTITUTION = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
ENV_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
ATLANTIS_APPLY = re.compile(r"atlantis\s+apply", re.IGNORECASE)
SCRIPT_TF_RISK = re.compile(r"\bterraform\b[^\n]*\b(apply|destroy)\b|atlantis\s+apply", re.IGNORECASE)
FALLBACK_RISK = re.compile(r"\bterraform\b[^\n]*\b(apply|destroy)\b|atlantis\s+apply", re.IGNORECASE)


def strip_heredoc_bodies(command: str) -> str:
    """heredoc 본문은 명령이 아니라 데이터이므로 판정 대상에서 뺀다."""
    kept, pending = [], []
    for line in command.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        kept.append(line)
        pending.extend(m.group(2) for m in HEREDOC_START.finditer(line))
    return "\n".join(kept)


def split_simple_commands(command: str) -> list[list[str]]:
    joined = command.replace("\\\n", " ").replace("\n", " ; ")
    lexer = shlex.shlex(joined, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    commands: list[list[str]] = [[]]
    for token in lexer:
        if token in COMMAND_SEPARATORS:
            commands.append([])
        else:
            commands[-1].append(token)
    return [w for w in commands if w]


def resolve(path: str, base: str) -> str:
    return os.path.normpath(os.path.join(base, os.path.expanduser(path)))


def unwrap(words: list[str]) -> tuple[list[str], list[str]]:
    """앞의 환경변수 대입과 래퍼(sudo, env, timeout 등)를 벗긴다. (대입 목록, 실제 명령)"""
    assigns: list[str] = []
    i = 0
    while i < len(words):
        w = words[i]
        if ENV_ASSIGNMENT.match(w):
            assigns.append(w); i += 1; continue
        if os.path.basename(w) in COMMAND_WRAPPERS:
            wrapper = os.path.basename(w); i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 1
            if wrapper == "timeout" and i < len(words) and re.match(r"^\d", words[i]):
                i += 1
            continue
        break
    return assigns, words[i:]


def check_terraform(args: list[str], assigns: list[str], cur_dir: str) -> list[str]:
    for a in assigns:
        if a.startswith("TF_CLI_ARGS") and "destroy" in a:
            return [f"TF_CLI_ARGS에 destroy가 있다: {a}"]
    chdir, sub, rest = None, None, []
    for i, a in enumerate(args):
        if a.startswith("-chdir="):
            chdir = a.split("=", 1)[1]
        elif a.startswith("-"):
            continue
        else:
            sub, rest = a, args[i + 1:]
            break
    tf_dir = resolve(chdir, cur_dir) if chdir else cur_dir
    if sub == "destroy":
        return ["terraform destroy"]
    if sub != "apply":
        return []
    positional, skip = [], False
    for a in rest:
        if skip:
            skip = False; continue
        if a in ("-destroy", "--destroy") or a.startswith(("-destroy=", "--destroy=")):
            return ["terraform apply -destroy"]
        if a in TF_VALUE_FLAGS:
            skip = True; continue
        if not a.startswith("-"):
            positional.append(a)
    if not positional:
        return ["planfile 없는 terraform apply (plan -out으로 만든 planfile만 허용)"]
    plan = positional[-1]
    try:
        out = subprocess.run(["terraform", f"-chdir={tf_dir}", "show", "-json", plan],
                             capture_output=True, text=True, timeout=SHOW_TIMEOUT_SEC)
        if out.returncode != 0:
            return [f"planfile을 읽지 못했다(fail-closed): {tf_dir} {plan}: {out.stderr.strip()[:300]}"]
        changes = json.loads(out.stdout).get("resource_changes") or []
    except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError) as e:
        return [f"planfile을 읽지 못했다(fail-closed): {tf_dir} {plan}: {e}"]
    deletes = [f"{','.join(c['change']['actions'])} {c['address']}"
               for c in changes if "delete" in c.get("change", {}).get("actions", [])]
    if deletes:
        return ["planfile에 삭제·교체가 있다. 사람이 apply한다:\n  " + "\n  ".join(deletes)]
    return []


def check_gh(args: list[str], cur_dir: str) -> list[str]:
    for i, a in enumerate(args):
        if ATLANTIS_APPLY.search(a):
            return ["gh로 atlantis apply 전송"]
        if a in ("-F", "--body-file") and i + 1 < len(args):
            path = resolve(args[i + 1], cur_dir)
            try:
                if ATLANTIS_APPLY.search(open(path, encoding="utf-8", errors="replace").read()):
                    return [f"gh --body-file에 atlantis apply: {path}"]
            except OSError:
                pass
    return []


def check_script(path: str, cur_dir: str) -> list[str]:
    full = resolve(path, cur_dir)
    if os.path.realpath(full) == GATE_SCRIPT:
        return []  # 공식 게이트 스크립트: apply 직전에 스스로 삭제 검사를 한다
    if not os.path.isfile(full):
        return []
    try:
        text = open(full, encoding="utf-8", errors="replace").read()
    except OSError:
        return [f"스크립트를 읽지 못했다(fail-closed): {full}"]
    body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    if SCRIPT_TF_RISK.search(body):
        return [f"스크립트 안에 terraform apply·destroy 또는 atlantis apply가 있다: {full} "
                f"(게이트 스크립트 {GATE_SCRIPT}만 허용)"]
    return []


def analyze(command: str, cwd: str, depth: int = 0) -> list[str]:
    if depth > 3:
        return []
    command = strip_heredoc_bodies(command)
    reasons: list[str] = []
    for m in COMMAND_SUBSTITUTION.finditer(command):
        reasons += analyze(m.group(1) or m.group(2) or "", cwd, depth + 1)
    try:
        commands = split_simple_commands(command)
    except ValueError:
        if FALLBACK_RISK.search(command):
            return reasons + ["명령을 파싱하지 못했고 terraform apply·destroy 문구가 있다(fail-closed)"]
        return reasons
    cur_dir = cwd
    for raw in commands:
        assigns, words = unwrap(raw)
        if not words:
            continue
        head = os.path.basename(words[0])
        args = words[1:]
        if head in ("cd", "pushd"):
            target = next((a for a in args if not a.startswith("-")), "~")
            cur_dir = resolve(target, cur_dir)
        elif head in SHELLS:
            if "-c" in args and args.index("-c") + 1 < len(args):
                reasons += analyze(args[args.index("-c") + 1], cur_dir, depth + 1)
            else:
                script = next((a for a in args if not a.startswith("-")), None)
                if script:
                    reasons += check_script(script, cur_dir)
        elif head in ("source", "."):
            if args:
                reasons += check_script(args[0], cur_dir)
        elif head == "terraform":
            reasons += check_terraform(args, assigns, cur_dir)
        elif head == "gh":
            reasons += check_gh(args, cur_dir)
        elif words[0].endswith(".sh") or "/" in words[0]:
            reasons += check_script(words[0], cur_dir)
    return reasons


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    if data.get("tool_name", "Bash") != "Bash":
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    if not re.search(r"terraform|atlantis|\bgh\b|\.sh\b|\bsource\b|^\s*\.\s|/", command, re.MULTILINE):
        return 0
    cwd = data.get("cwd") or os.getcwd()
    reasons = analyze(command, cwd)
    if reasons:
        sys.stderr.write("BLOCKED (tf-apply-guard): " + "\n".join(reasons) + "\n"
                         "삭제가 있는 terraform 변경은 사람이 실행한다. 명령을 사용자에게 보여 주라.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
