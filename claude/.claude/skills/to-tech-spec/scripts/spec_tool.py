#!/usr/bin/env python3
"""Tech Spec 실행 폴더 관리, 포맷 lint, HTML 렌더, 리뷰 집계.

  spec_tool.py init <slug> --title "<제목>"            실행 폴더 생성, 경로 출력(날짜와 상관없이 같은 slug가 있으면 거부)
  spec_tool.py link-research <run_dir> <research_run>   research:deep 실행 폴더를 research/로 연결
  spec_tool.py lint <run_dir>                          렌더 전 깨짐 검사(토글 순서·짝, em dash, 목록 들여쓰기)
  spec_tool.py render <run_dir> [--round N]            spec.md → spec.html (--round 기본값: run.json의 마지막 리뷰 라운드)
  spec_tool.py set-final <run_dir> --notion <URL>      최종본을 Notion으로 기록(run.json final·notion_url, spec.md H1 아래 초안 배너)
  spec_tool.py snapshot <run_dir> --round N            spec.md → history/spec-rN.md (있으면 거부)
  spec_tool.py snapshot <run_dir> --draft              spec.md → history/draft-<시각>.md
  spec_tool.py reviews <run_dir> --stage plan|spec --round N
                                                       리뷰 JSON에 id 부여, 처리 상태 집계, 미판정 id 출력
  spec_tool.py diff / briefing                         현재 흐름에서 쓰지 않음

python-markdown(tables, fenced_code, md_in_html, toc, sane_lists)만 쓴다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
RUNS = Path.home() / ".claude" / "tech-spec-runs"
# 본문의 미정 표시. `(미정)`은 H3 제목(핵심 선택이 미정), `(미정: 누가, 무엇을 보고, 추천)`은 본문(일부만 미정)
UNDECIDED_RE = re.compile(r"\(미정(:[^)]*)?\)")
BASIS_SUMMARY_RE = re.compile(r"<summary>\s*근거와 고민([^<]*)</summary>")
OBJECTIVE_RE = re.compile(r"^>\s*\[!objective\]\s*(.+)$", re.IGNORECASE)
FINAL_BANNER = "> 초안입니다. 최종본은 Notion: {url}"
FINAL_BANNER_RE = re.compile(r"^>\s*초안입니다\. 최종본은 Notion:")
SEVERITIES = ("blocker", "major", "minor")
# render가 치환하는 템플릿 자리표시자. 렌더 뒤에 남으면 템플릿과 렌더 코드가 어긋난 것이다
PLACEHOLDERS = ("TITLE", "OBJECTIVE", "META", "TOC", "DECISIONS", "BODY", "FOOTER")
DETAILS_TAG_RE = re.compile(r"<details\b|</details\s*>")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
ADJ_ROW_RE = re.compile(r"^\s*-?\s*`?([\w-]+-r\d+-\d+)`?\s*\|\s*(수용|기각|보류)\s*(?:\|([^|]*))?(?:\|(.*))?$")
# 리뷰 지적의 처리 상태. 판정(수용/기각/보류)과 반영 여부를 나눠 본다
APPLIED, ACCEPTED_UNAPPLIED, ON_HOLD, REJECTED, UNDECIDED = "반영", "수용·미반영", "보류", "기각", "미판정"
UNRESOLVED = (ACCEPTED_UNAPPLIED, UNDECIDED)


def out(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def run_path(p: str) -> Path:
    run = Path(p).expanduser().resolve()
    if not run.is_dir():
        sys.exit(f"run_dir not found: {run}")
    return run


def strip_code(text: str) -> list[tuple[int, str, bool]]:
    """(줄번호, 줄, 코드블록 안 여부) 목록."""
    rows, fence = [], None
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\s*(```|~~~)", line)
        if m:
            if fence is None:
                fence = m.group(1)
            elif m.group(1) == fence:
                fence = None
            rows.append((i, line, True))
            continue
        rows.append((i, line, fence is not None))
    return rows


def sections(text: str) -> dict[str, str]:
    """H2/H3 제목 경로 → 본문. 'H2' 또는 'H2 > H3' 키."""
    result: dict[str, list[str]] = {}
    h2 = h3 = None
    for _, line, in_code in strip_code(text):
        if not in_code and line.startswith("## "):
            h2, h3 = line[3:].strip(), None
            result.setdefault(h2, [])
            continue
        if not in_code and line.startswith("### ") and h2:
            h3 = line[4:].strip()
            result.setdefault(f"{h2} > {h3}", [])
            continue
        key = f"{h2} > {h3}" if h3 else h2
        if key:
            result[key].append(line)
            if h3:
                result[h2].append(line)
    return {k: "\n".join(v).strip() for k, v in result.items()}


# ---------------------------------------------------------------- init

def existing_runs(slug: str) -> list[Path]:
    """날짜와 상관없이 같은 slug의 실행 폴더를 찾는다."""
    pattern = re.compile(rf"\d{{4}}-\d{{2}}-\d{{2}}-{re.escape(slug)}")
    return sorted(p for p in RUNS.glob(f"*-{slug}") if p.is_dir() and pattern.fullmatch(p.name))


def cmd_init(a) -> int:
    # 같은 작업을 다른 날 새 폴더로 시작하면 이전 리뷰·이력과 갈라지므로 날짜와 상관없이 거부한다
    found = existing_runs(a.slug)
    if found:
        listed = "\n".join(f"  {p}" for p in found)
        sys.exit(f"같은 slug의 실행 폴더가 이미 있다:\n{listed}\n"
                 "같은 작업이면 그 폴더로 재개한다. 다른 작업이면 slug를 바꾼다")
    run = RUNS / f"{dt.date.today().isoformat()}-{a.slug}"
    for sub in ("reviews", "history", "context"):
        (run / sub).mkdir(parents=True)
    (run / "run.json").write_text(json.dumps({"title": a.title, "slug": a.slug,
                                              "created": dt.datetime.now().isoformat(timespec="seconds"),
                                              "artifact_url": "", "research_run": "", "review_round": 0,
                                              "final": "artifact", "notion_url": ""},
                                             ensure_ascii=False, indent=1), encoding="utf-8")
    (run / "adjudication.md").write_text(
        "# 리뷰 판정 기록\n\n형식: `issue_id | 수용 / 기각 / 보류 | 근거 | 반영 위치`\n"
        "반영 위치는 수용한 지적을 spec.md에 반영한 뒤 채운다. 비어 있으면 미반영으로 센다\n\n", encoding="utf-8")
    print(run)
    return 0


def cmd_set_final(a) -> int:
    """최종본이 Notion으로 옮겨졌음을 기록한다. 실행 스킬이 run.json으로 스펙 위치를 정하고, 초안에도 표시가 남게 한다.
    다시 돌려도 결과가 같다(배너는 한 줄만 두고 URL만 바꾼다)."""
    run = run_path(a.run_dir)
    url = a.notion.strip()
    if not url.startswith("http"):
        sys.exit(f"Notion URL이 아니다: {url}")
    meta_path = run / "run.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["final"], meta["notion_url"] = "notion", url
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    spec = run / "spec.md"
    lines = spec.read_text(encoding="utf-8").splitlines()
    kept: list[str] = []
    for ln in lines:
        if FINAL_BANNER_RE.match(ln):
            if kept and kept[-1] == "":  # 넣을 때 함께 넣은 앞 빈 줄도 뺀다. 본문의 다른 빈 줄은 건드리지 않는다
                kept.pop()
            continue
        kept.append(ln)
    h1 = next((i for i, ln in enumerate(kept) if ln.startswith("# ")), -1)
    kept[h1 + 1:h1 + 1] = ["", FINAL_BANNER.format(url=url)]
    spec.write_text("\n".join(kept) + "\n", encoding="utf-8")
    out({"final": "notion", "notion_url": url, "spec": str(spec)})
    return 0


def final_banner(meta: dict) -> str:
    if meta.get("final") != "notion" or not meta.get("notion_url"):
        return ""
    url = html.escape(meta["notion_url"], quote=True)
    return (f'<div class="final-banner"><span class="label">초안</span>'
            f'최종본은 Notion: <a href="{url}">{url}</a></div>\n  ')


def cmd_link_research(a) -> int:
    run = run_path(a.run_dir)
    target = Path(a.research_run).expanduser().resolve()
    if not target.is_dir():
        sys.exit(f"research run not found: {target}")
    link = run / "research"
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(target)
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    meta["research_run"] = str(target)
    (run / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    out({"linked": str(link), "target": str(target),
         "files": sorted(p.name for p in target.iterdir())[:40]})
    return 0


# ---------------------------------------------------------------- lint

# 처음 읽는 사람이 뜻을 짐작하기 어려운 표현. 정본: ~/.claude/docs/notion-writing-style.md "쉬운 표현"의 사례 표.
AWKWARD_TERMS = {
    "있었던 일과 왜 지금인가": "사건과 착수 이유를 라벨 둘로 나눈다",
    "왜 사슬": "원인",
    "**본질**": "**핵심 문제**",
    "단순화한 모델": "핵심 관계",
    "걷어 낸 것": "제외한 변수",
    "집계한 것": "합친 변수",
    "모델 확인": "관측과 대조",
    "부차 문제": "함께 다룰 문제",
    "가르는 관측": "구분하는 관측",
    "안 풀면": "그대로 두면",
}


DIAGRAM_MAX = 6  # spec-format "다이어그램" 등급별 상한 중 가장 큰 값(prod). 등급 비교는 Claude가 한다
MERMAID_OPEN_RE = re.compile(r"^(\s*)(```|~~~)\s*mermaid\b")
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")


def mermaid_blocks(text: str) -> list[tuple[int, int, bool]]:
    """mermaid 펜스 목록: (시작 줄, 끝 줄, 들여쓰기 여부). 줄 번호는 1부터. 들여 쓴 펜스는 목록 안이라 렌더되지 않는다."""
    blocks, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        m = MERMAID_OPEN_RE.match(lines[i])
        if not m:
            i += 1
            continue
        fence, j = m.group(2), i + 1
        while j < len(lines) and not lines[j].strip().startswith(fence):
            j += 1
        blocks.append((i + 1, min(j, len(lines) - 1) + 1, bool(m.group(1))))
        i = j + 1
    return blocks


def lint_text(text: str) -> dict:
    """렌더 전 깨짐만 확인한다. 형식과 내용 품질은 함께 쓰기 대화와 리뷰가 본다.

    errors: `<details>` 순서·짝 불일치(토글이 깨진다), em dash(전역 하드 가드레일, mermaid 라벨 포함),
            들여 쓴 mermaid 펜스(목록 안이라 그림 대신 코드로 찍힌다).
    warnings: 목록 들여쓰기가 4칸 배수가 아님(중첩 목록이 깨진다), 어색한 표현(AWKWARD_TERMS),
              그림 수가 DIAGRAM_MAX 초과.
    stats: 미정 배너와 최종 보고에 쓰는 집계.
    """
    errors, warnings = [], []
    body = [(i, l) for i, l, c in strip_code(text) if not c]
    for i, l in body:
        if "\u2014" in l:
            errors.append(f"{i}행: em dash(U+2014) 사용")
        m = re.match(r"^( +)(?:[-*+]|\d+\.) ", l)
        if m and len(m.group(1)) % 4:
            warnings.append(f"{i}행: 목록 들여쓰기가 4칸 배수가 아니다(렌더 시 중첩이 깨짐)")
        for term, better in AWKWARD_TERMS.items():
            if term in l:
                warnings.append(f"{i}행: 어색한 표현 '{term}' → '{better}'")
    errors += details_errors(body)
    blocks = mermaid_blocks(text)
    all_lines = text.splitlines()
    in_mermaid = set()
    for start, end, indented in blocks:
        if indented:
            errors.append(f"{start}행: mermaid 펜스가 들여쓰기돼 있다(목록 안이면 그림 대신 코드로 찍힌다). 목록 밖 최상위로 옮긴다")
        for n in range(start, end + 1):
            in_mermaid.add(n)
            if "\u2014" in all_lines[n - 1]:
                errors.append(f"{n}행: em dash(U+2014) 사용 (mermaid 라벨)")
    images = [m.group(1) for i, l in body for m in IMAGE_RE.finditer(l)]
    diagrams = len(blocks) + len(images)
    if diagrams > DIAGRAM_MAX:
        warnings.append(f"그림이 {diagrams}개다(mermaid {len(blocks)}, 이미지 {len(images)}). spec-format \"다이어그램\" 등급별 상한을 넘는지 보고 뺄 그림을 제안한다")
    # 토글과 mermaid 펜스는 분량에서 뺀다. 그림 수는 위 상한이 따로 막는다
    no_mermaid = "\n".join(l for n, l in enumerate(all_lines, 1) if n not in in_mermaid)
    body_chars = len(re.sub(r"<details[\s\S]*?</details>", "", no_mermaid))
    if body_chars > 15000:
        warnings.append(f"본문(토글 제외)이 {body_chars}자다. spec-format \"분량\" 기준을 넘는지 보고 줄일 곳을 제안한다")
    sec = sections(text)
    undecided_h3, undecided_inline = collect_undecided(body)
    stats = {
        "h3": [k.split(" > ", 1)[1] for k in sec if " > " in k],
        "undecided_h3": undecided_h3,
        "undecided_inline": undecided_inline,
        "basis_toggles": len(BASIS_SUMMARY_RE.findall(text)),
        "unconfirmed_cause": len(re.findall(r"\(원인 미확인\)", text)),
        "chars": len(text),
        "body_chars": body_chars,
        "diagrams": {"mermaid": len(blocks), "images": len(images)},
    }
    return {"ok": not errors, "errors": errors, "warnings": warnings, "stats": stats}


def details_errors(body: list[tuple[int, str]]) -> list[str]:
    """`<details>`를 스택으로 따라가 닫는 태그가 먼저 오거나 닫히지 않은 토글을 줄 번호로 알린다. 인라인 코드 안의 태그는 본문이 아니다."""
    errors, stack = [], []
    for i, l in body:
        for tag in DETAILS_TAG_RE.findall(INLINE_CODE_RE.sub("", l)):
            if not tag.startswith("</"):
                stack.append(i)
            elif stack:
                stack.pop()
            else:
                errors.append(f"{i}행: 열리지 않은 </details>")
    errors += [f"{i}행: 닫히지 않은 <details>" for i in stack]
    return errors


def collect_undecided(body: list[tuple[int, str]]) -> tuple[list[str], int]:
    """미정 표시를 모은다. 소제목의 미정은 제목 목록으로, 본문의 미정은 개수로 센다."""
    headings, inline = [], 0
    for _, l in body:
        for _m in UNDECIDED_RE.finditer(l):
            if l.startswith("#"):
                headings.append(l.lstrip("#").strip())
                break
            inline += 1
    return headings, inline


def cmd_lint(a) -> int:
    run = run_path(a.run_dir)
    spec = run / "spec.md"
    if not spec.exists():
        sys.exit("spec.md not found")
    res = lint_text(spec.read_text(encoding="utf-8"))
    out(res)
    return 0 if res["ok"] else 1


# ---------------------------------------------------------------- render

def review_meta(run: Path, rnd: int) -> str:
    """메타 줄 칩. 라운드 rnd 지적을 처리 상태별로 센다: 미해결(미판정, 수용했지만 미반영)은 심각도별, 반영·보류·기각은 건수."""
    chips = [f"<span>{dt.date.today().isoformat()}</span>"]
    files = list((run / "reviews").glob(f"*-spec-r{rnd}.json")) if rnd else []
    if not files:
        chips.append('<span class="chip yellow">리뷰 전</span>')
        return "\n    ".join(chips)
    rows = adjudication_rows(run)
    unresolved = {s: 0 for s in SEVERITIES}
    by_status = {APPLIED: 0, ON_HOLD: 0, REJECTED: 0}
    for f in files:
        for it in json.loads(f.read_text(encoding="utf-8")).get("issues", []):
            status = issue_status(it.get("id", ""), rows)
            if status in UNRESOLVED:
                unresolved[it.get("severity", "minor")] = unresolved.get(it.get("severity", "minor"), 0) + 1
            else:
                by_status[status] += 1
    blocking = unresolved["blocker"] + unresolved["major"]
    chips.append(f'<span class="chip gray">라운드 {rnd} 리뷰</span>')
    chips.append(f'<span class="chip {"red" if blocking else "green"}">미해결 blocker {unresolved["blocker"]} · '
                 f'major {unresolved["major"]} · minor {unresolved["minor"]}</span>')
    chips.append(f'<span class="chip green">반영 {by_status[APPLIED]}</span>')
    chips.append(f'<span class="chip {"yellow" if by_status[ON_HOLD] else "gray"}">보류 {by_status[ON_HOLD]}</span>')
    chips.append(f'<span class="chip gray">기각 {by_status[REJECTED]}</span>')
    return "\n    ".join(chips)


def render_markdown(md_text: str) -> tuple[str, str]:
    import markdown  # noqa: PLC0415
    md = markdown.Markdown(extensions=["tables", "fenced_code", "md_in_html", "sane_lists", "toc"],
                           extension_configs={"toc": {"toc_depth": "2-3", "slugify": slug_ko}})
    body = md.convert(md_text)
    toc_html = md.toc  # type: ignore[attr-defined]
    toc_html = re.sub(r'^<div class="toc">\s*|\s*</div>\s*$', "", toc_html.strip())
    toc_html = toc_html.replace("<ul>", "<ol>").replace("</ul>", "</ol>")

    def task(m: re.Match) -> str:
        checked = " checked" if m.group(2).lower() == "x" else ""
        return f'<li class="task">{m.group(1) or ""}<input type="checkbox" disabled{checked} aria-label="할 일">'

    body = re.sub(r"<li>(<p>)?\[([ xX])\]\s?", task, body)
    # mermaid 펜스는 Artifact가 기본 렌더하는 <pre class="mermaid">로 바꾸고, Notion으로 옮길 원문을 접힌 토글로 붙인다
    body = re.sub(r'<pre><code class="language-mermaid">(.*?)</code></pre>',
                  lambda m: (f'<div class="diagram"><pre class="mermaid">{m.group(1)}</pre></div>'
                             f'<details class="mermaid-src"><summary>mermaid 원문 (Notion mermaid 코드 블록에 붙여넣기)</summary>'
                             f'<pre><code>{m.group(1)}</code></pre></details>'), body, flags=re.S)
    # 근거 표기 [@c123] → 작은 위첨자 칩
    body = re.sub(r"\[@(c\d{3})\]", r'<sup class="cite" title="research claim \1">\1</sup>', body)
    body = re.sub(r"<table>", '<div class="table-wrap"><table>', body)
    body = re.sub(r"</table>", "</table></div>", body)

    def widen(m: re.Match) -> str:  # 열이 4개 이상인 표는 본문 폭보다 넓게 편다
        head = re.search(r"<tr>(.*?)</tr>", m.group(0), flags=re.S)
        cols = len(re.findall(r"<th[ >]", head.group(1))) if head else 0
        return m.group(0).replace('<div class="table-wrap">', f'<div class="table-wrap wide cols-{cols}">', 1) if cols >= 4 else m.group(0)

    body = re.sub(r'<div class="table-wrap"><table>.*?</table></div>', widen, body, flags=re.S)
    body = mark_undecided(body)
    body = strike(body)
    return body, toc_html


def strike(body: str) -> str:
    """`~~기각한 선택지~~`를 취소선으로 바꾼다(python-markdown 기본 확장에 없다). 코드 블록은 건드리지 않는다."""
    parts = re.split(r"(<pre.*?</pre>|<code>.*?</code>)", body, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", parts[i])
    return "".join(parts)


def mark_undecided(body: str) -> str:
    """본문의 `(미정`(옛 표기 `(미결정` 포함) 표시를 노란 표시로 바꾼다(코드 블록 제외)."""
    parts = re.split(r"(<pre.*?</pre>|<code>.*?</code>)", body, flags=re.S)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"\((미정|미결정)", r'(<mark class="undecided">\1</mark>', parts[i])
    return "".join(parts)


def undecided_banner(body: str) -> str:
    """미정이 붙은 소제목과 본문 미정 건수를 목차와 본문 사이 배너로 보여 준다. 소제목을 누르면 그 자리로 간다."""
    heads = []
    for hid, inner in re.findall(r'<h[23] id="([^"]+)"[^>]*>(.*?)</h[23]>', body, flags=re.S):
        if 'class="undecided"' in inner:
            heads.append((hid, html.escape(html.unescape(re.sub(r"<[^>]+>", "", inner).strip()))))
    inline = body.count('class="undecided"') - len(heads)
    if not heads and not inline:
        return ""
    lis = "".join(f'<li><a class="decide-name" href="#{hid}">{name}</a></li>' for hid, name in heads)
    group = f'<div class="decide-group"><span class="chip yellow">소제목</span><ul>{lis}</ul></div>' if heads else ""
    count = f"미정 {len(heads) + inline}건"
    detail = f'<span class="decide-hint">소제목 {len(heads)}건, 본문 {inline}건. 본문의 노란 표시를 찾는다</span>'
    return f'<div class="decide-banner"><span class="decide-count">{count}</span>{detail}{group}</div>'


def slug_ko(value: str, separator: str) -> str:
    value = re.sub(r"[^\w\s가-힣-]", "", value).strip().lower()
    return re.sub(r"[\s]+", separator, value) or "section"


def embed_images(body: str, run: Path) -> tuple[str, list[str], list[str]]:
    """로컬 이미지 경로를 data URI로 바꾼다(Artifact는 로컬 파일을 못 읽는다). (본문, 넣은 파일 절대 경로, 못 찾은 경로)."""
    import base64  # noqa: PLC0415
    import mimetypes  # noqa: PLC0415
    embedded, missing = [], []

    def repl(m: re.Match) -> str:
        src = html.unescape(m.group(1))
        if src.startswith(("http://", "https://", "data:")):
            return m.group(0)
        path = Path(src).expanduser()
        if not path.is_absolute():
            path = run / path
        if not path.is_file():
            missing.append(src)
            return m.group(0)
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        embedded.append(str(path.resolve()))
        return f'src="data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"'

    body = re.sub(r'src="([^"]+)"', repl, body)
    return body, embedded, missing


def cmd_render(a) -> int:
    run = run_path(a.run_dir)
    src = run / (a.src or "spec.md")
    text = src.read_text(encoding="utf-8")
    lines = text.splitlines()
    title, objective, keep = "Tech Spec", "", []
    for line in lines:
        if line.startswith("# ") and title == "Tech Spec":
            title = line[2:].strip()
            continue
        if FINAL_BANNER_RE.match(line):  # HTML 배너는 run.json으로 넣으므로 본문에서 뺀다
            continue
        m = OBJECTIVE_RE.match(line)
        if m and not objective:
            objective = m.group(1).strip()
            continue
        keep.append(line)
    body, toc = render_markdown("\n".join(keep))
    body, embedded, missing = embed_images(body, run)
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    footer = f"to-tech-spec · 실행 폴더 {html.escape(run.name)}"
    if meta.get("research_run"):
        footer += f" · 리서치 {html.escape(Path(meta['research_run']).name)}"
    tmpl = (SKILL / "assets" / "spec.html.tmpl").read_text(encoding="utf-8")
    if not objective:
        tmpl = re.sub(r'\s*<div class="objective">.*?</div>', "", tmpl, count=1, flags=re.S)
    rnd = a.round if a.round is not None else int(meta.get("review_round", 0))
    meta_html = review_meta(run, rnd)
    if a.label:
        meta_html = f'<span class="chip yellow">{html.escape(a.label)}</span>\n    ' + meta_html
    page = (tmpl.replace("{{TITLE}}", html.escape(title)).replace("{{OBJECTIVE}}", html.escape(objective))
            .replace("{{META}}", meta_html).replace("{{TOC}}", toc).replace("{{DECISIONS}}", final_banner(meta) + undecided_banner(body))
            .replace("{{BODY}}", body).replace("{{FOOTER}}", footer))
    dest = run / (a.out or "spec.html")
    dest.write_text(page, encoding="utf-8")
    is_spec = bool(objective)  # 브리핑처럼 Objective가 없는 문서는 스펙 전용 검사를 건너뛴다
    structure = check_html_structure(page, text if is_spec else "", is_spec)
    out({"html": str(dest), "bytes": dest.stat().st_size, "title": title, "objective": bool(objective), "review_round": rnd,
         "images_embedded": len(embedded), "images_missing": missing,
         # Notion으로 옮길 때: PNG는 직접 업로드, mermaid는 spec.md 원문을 Notion mermaid 코드 블록으로
         "diagrams": {"mermaid": len(mermaid_blocks(text)), "png_files": embedded}, "structure": structure})
    return 0  # 구조 검사는 경고만 싣는다. 렌더를 멈추지 않는다


def check_html_structure(page: str, md_text: str, is_spec: bool) -> dict:
    """렌더 결과가 템플릿대로 나왔는지 본다. 템플릿이나 렌더 코드가 고장 난 경우를 알리는 경고이며 렌더를 막지 않는다."""
    warnings = []
    left = [n for n in PLACEHOLDERS if "{{" + n + "}}" in page]
    if left:
        warnings.append(f"치환되지 않은 템플릿 자리표시자가 남았다: {left}")
    order = ["<h1>", '<nav class="toc"', '<article class="doc">', "<footer>"]
    pos = [page.find(t) for t in order]
    if any(x < 0 for x in pos):
        warnings.append(f"필수 블록이 없다: {[t for t, x in zip(order, pos) if x < 0]}")
    elif pos != sorted(pos):
        warnings.append("블록 순서가 H1 → 목차 → 본문 → footer가 아니다")
    toc = re.search(r'<nav class="toc".*?</nav>', page, flags=re.S)
    toc_links = len(re.findall(r"<a href=", toc.group(0))) if toc else 0
    if is_spec and re.search(r"\(미정", md_text) and '<div class="decide-banner"' not in page:
        warnings.append("본문에 미정이 있는데 미정 배너가 없다")
    return {"warnings": warnings, "stats": {"toc_links": toc_links}}


# ---------------------------------------------------------------- snapshot / diff

def cmd_snapshot(a) -> int:
    """리뷰한 버전을 고정한다. 리뷰어의 직전 수정 검증이 이 파일에 기대므로 이미 있는 파일은 덮어쓰지 않는다."""
    run = run_path(a.run_dir)
    if a.draft:
        dest = run / "history" / f"draft-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
        src = run / "spec.md"
    elif a.round is None:
        sys.exit("--round N 또는 --draft가 필요하다")
    elif a.plan:
        dest, src = run / "history" / f"plan-v{a.round}.md", run / "plan.md"
    else:
        dest, src = run / "history" / f"spec-r{a.round}.md", run / "spec.md"
    if dest.exists():
        sys.exit(f"이미 있다: {dest}\n이 라운드는 이미 고정됐다. 새 리뷰면 다음 라운드 번호를, 리뷰와 무관한 보관이면 --draft를 쓴다")
    shutil.copyfile(src, dest)
    print(dest)
    return 0


def cmd_diff(a) -> int:
    """history/spec-r(N-1).md 대비 바뀐 섹션을 출력한다. 현재 흐름에서 쓰지 않음(재게시한 Artifact로 전체를 본다)."""
    run = run_path(a.run_dir)
    prev = run / "history" / f"spec-r{a.round - 1}.md"
    if not prev.exists():
        sys.exit(f"{prev.name} not found")
    old, new = sections(prev.read_text(encoding="utf-8")), sections((run / "spec.md").read_text(encoding="utf-8"))
    changed = [k for k in new if old.get(k) != new[k] and " > " in k or (k not in old)]
    # H2 단위 변경은 H3가 없는 H2(예상 질문, 마일스톤 등)만 따로 본다
    for k in new:
        if " > " not in k and not any(x.startswith(k + " > ") for x in new) and old.get(k) != new[k] and k not in changed:
            changed.append(k)
    removed = [k for k in old if k not in new]
    out({"changed": changed, "removed": removed})
    for k in changed:
        print(f"\n----- {k}\n{new[k]}")
    return 0


# ---------------------------------------------------------------- reviews

def adjudication_rows(run: Path) -> dict[str, tuple[str, str, str]]:
    """adjudication.md의 `id | 판정 | 근거 | 반영 위치` 줄을 id → (판정, 근거, 반영 위치)로 읽는다."""
    rows = {}
    adj = run / "adjudication.md"
    if adj.exists():
        for line in adj.read_text(encoding="utf-8").splitlines():
            m = ADJ_ROW_RE.match(line)
            if m:
                rows[m.group(1)] = (m.group(2), (m.group(3) or "").strip(), (m.group(4) or "").strip())
    return rows


def issue_status(issue_id: str, rows: dict[str, tuple[str, str, str]]) -> str:
    """판정과 반영 여부로 처리 상태를 정한다. 수용은 반영 위치가 채워져야 반영으로 본다."""
    if issue_id not in rows:
        return UNDECIDED
    verdict, _, applied_at = rows[issue_id]
    if verdict == "수용":
        return APPLIED if applied_at and applied_at != "미반영" else ACCEPTED_UNAPPLIED
    return ON_HOLD if verdict == "보류" else REJECTED


def cross_check_summary(run: Path, files: list[Path], stage: str, rnd: int) -> dict:
    """reviews/xcheck/<검토자>-<stage>-rN.json: 다른 리뷰어의 blocker·major 지적을 valid/partial/invalid로 본 결과."""
    targets = {}
    for f in files:
        try:
            for it in json.loads(f.read_text(encoding="utf-8")).get("issues", []):
                if it.get("severity") in ("blocker", "major") and it.get("id"):
                    targets[it["id"]] = f.name.split("-", 1)[0]
        except json.JSONDecodeError:
            continue
    verdicts: dict[str, dict] = {}
    for f in sorted((run / "reviews" / "xcheck").glob(f"*-{stage}-r{rnd}.json")):
        checker = f.name.split("-", 1)[0]
        try:
            for it in json.loads(f.read_text(encoding="utf-8")).get("assessments", []):
                verdicts[it.get("id", "")] = {"by": checker, "verdict": it.get("verdict"), "reason": it.get("reason", ""),
                                              "corrected_fix": it.get("corrected_fix", "")}
        except json.JSONDecodeError:
            continue
    if not verdicts:
        return {"done": False, "targets": len(targets)}
    count = {"valid": 0, "partial": 0, "invalid": 0}
    for v in verdicts.values():
        count[v["verdict"]] = count.get(v["verdict"], 0) + 1
    return {"done": True, "targets": len(targets), "assessed": len(verdicts), "by_verdict": count,
            "disputed": {k: v for k, v in verdicts.items() if v["verdict"] in ("partial", "invalid")},
            "not_assessed": sorted(k for k in targets if k not in verdicts)}


def duplicate_candidates(files: list[Path]) -> list[list[str]]:
    """서로 다른 리뷰어가 같은 섹션에서 같은 원문·문제를 짚은 지적 쌍. 현재 흐름에서 쓰지 않음(판정은 지적마다 직접 한다)."""
    items = []
    for f in files:
        try:
            for it in json.loads(f.read_text(encoding="utf-8")).get("issues", []):
                words = set(re.findall(r"[\w가-힣]{2,}", f"{it.get('quote', '')} {it.get('problem', '')}"))
                items.append((f.name.split("-", 1)[0], it.get("id", ""), it.get("section", "").split(" > ")[0], words))
        except json.JSONDecodeError:
            continue
    pairs = []
    for i, (r1, id1, s1, w1) in enumerate(items):
        for r2, id2, s2, w2 in items[i + 1:]:
            if r1 != r2 and s1 == s2 and w1 and w2 and len(w1 & w2) / min(len(w1), len(w2)) >= 0.35:
                pairs.append([id1, id2])
    return pairs


def cmd_reviews(a) -> int:
    run = run_path(a.run_dir)
    files = sorted((run / "reviews").glob(f"*-{a.stage}-r{a.round}.json"))
    if not files:
        sys.exit(f"no reviews/*-{a.stage}-r{a.round}.json")
    rows = adjudication_rows(run)
    table, undecided, questions = [], [], []
    open_bm, on_hold_bm = [], []
    for f in files:
        reviewer = f.name.split("-", 1)[0]
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            table.append({"reviewer": reviewer, "error": f"invalid json: {e}"})
            continue
        changed = False
        for k, it in enumerate(data.get("issues", []), 1):
            if not it.get("id"):
                it["id"] = f"{reviewer}-{a.stage}-r{a.round}-{k:02d}"
                changed = True
        if changed:
            f.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        counts = {s: 0 for s in SEVERITIES}
        by_status = {s: 0 for s in (APPLIED, ACCEPTED_UNAPPLIED, ON_HOLD, REJECTED, UNDECIDED)}
        for it in data.get("issues", []):
            sev = it.get("severity", "minor")
            status = issue_status(it["id"], rows)
            counts[sev] = counts.get(sev, 0) + 1
            by_status[status] += 1
            if status == UNDECIDED:
                undecided.append(it["id"])
            if sev in ("blocker", "major"):
                if status in UNRESOLVED:
                    open_bm.append(it["id"])
                elif status == ON_HOLD:
                    on_hold_bm.append(it["id"])
        questions += data.get("expected_questions", [])
        table.append({"reviewer": reviewer, "verdict": data.get("verdict"), "counts": counts,
                      "by_status": by_status, "summary": data.get("summary", "")})
    if a.stage == "spec":
        record_review_round(run, a.round)
    out({"stage": a.stage, "round": a.round, "reviewers": table, "undecided_ids": undecided,
         "cross_check": cross_check_summary(run, files, a.stage, a.round),
         "expected_questions": questions,
         "unresolved_blocker_major": open_bm, "on_hold_blocker_major": on_hold_bm,
         "converged": not open_bm and not any("error" in r for r in table)})
    return 0


def record_review_round(run: Path, rnd: int) -> None:
    """render의 --round 기본값이 되도록 마지막으로 집계한 스펙 리뷰 라운드를 run.json에 남긴다."""
    meta_path = run / "run.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if rnd > int(meta.get("review_round", 0)):
        meta["review_round"] = rnd
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- briefing

def section_changes(old_text: str, new_text: str) -> list[str]:
    import difflib  # noqa: PLC0415
    old, new = sections(old_text), sections(new_text)
    out_rows = []
    keys = list(dict.fromkeys(list(old) + list(new)))
    for k in keys:
        if " > " not in k and any(x.startswith(k + " > ") for x in keys):
            continue  # H3가 있는 H2는 H3 단위로만 본다
        a_, b_ = old.get(k, ""), new.get(k, "")
        if a_ == b_:
            continue
        diff = list(difflib.unified_diff(a_.splitlines(), b_.splitlines(), lineterm="", n=0))
        plus = sum(1 for d in diff if d.startswith("+") and not d.startswith("+++"))
        minus = sum(1 for d in diff if d.startswith("-") and not d.startswith("---"))
        state = "신설" if k not in old else ("삭제" if k not in new else "수정")
        out_rows.append(f"| {k} | {state} | +{plus} / -{minus} |")
    return out_rows


def cmd_briefing(a) -> int:
    """리뷰 흐름 브리핑(briefing.md) 골격을 만든다. 현재 흐름에서 쓰지 않음."""
    run = run_path(a.run_dir)
    meta = json.loads((run / "run.json").read_text(encoding="utf-8"))
    adj = adjudication_rows(run)
    hist = run / "history"
    plans = sorted(hist.glob("plan-v*.md"), key=lambda p: int(re.search(r"v(\d+)", p.name).group(1)))
    specs = sorted(hist.glob("spec-r*.md"), key=lambda p: int(re.search(r"r(\d+)", p.name).group(1)))
    lines = [f"# 리뷰 흐름 브리핑: {meta.get('title', '')}", "",
             "## 흐름", ""]
    flow = ["자료 수집(research:deep, codex 교차 수집, 사내 조사)"]
    for stage, versions in (("plan", plans), ("spec", specs)):
        rounds = sorted({int(m.group(1)) for f in (run / "reviews").glob(f"*-{stage}-r*.json")
                         if (m := re.search(r"-r(\d+)\.json$", f.name))})
        label = "1차 계획" if stage == "plan" else "Tech Spec"
        for i, v in enumerate(versions, 1):
            flow.append(f"{label} {v.stem.split('-')[1]}")
            if i <= len(rounds):
                revs = sorted({f.name.split("-", 1)[0] for f in (run / "reviews").glob(f"*-{stage}-r{rounds[i-1]}.json")})
                flow.append(f"{label} 리뷰 r{rounds[i-1]}({', '.join(revs)})")
    if (run / "spec.md").exists():
        flow.append("최종 Tech Spec")
    lines.append(" → ".join(flow))
    lines.append("")

    for stage, label in (("plan", "1차 계획"), ("spec", "Tech Spec")):
        files = sorted((run / "reviews").glob(f"*-{stage}-r*.json"))
        if not files:
            continue
        rounds = sorted({int(re.search(r"-r(\d+)\.json$", f.name).group(1)) for f in files})
        for rnd in rounds:
            lines += [f"## {label} 리뷰 r{rnd}", "", "| 리뷰어 | 판정 | blocker | major | minor | 수용 | 기각 | 보류 |",
                      "|--------|------|---------|-------|-------|------|------|------|"]
            detail = []
            for f in sorted((run / "reviews").glob(f"*-{stage}-r{rnd}.json")):
                reviewer = f.name.split("-", 1)[0]
                data = json.loads(f.read_text(encoding="utf-8"))
                issues = data.get("issues", [])
                c = {s_: sum(1 for i in issues if i.get("severity") == s_) for s_ in SEVERITIES}
                d = {k: sum(1 for i in issues if adj.get(i.get("id", ""), ("",))[0] == k) for k in ("수용", "기각", "보류")}
                lines.append(f"| {reviewer} | {data.get('verdict', '')} | {c['blocker']} | {c['major']} | {c['minor']} | "
                             f"{d['수용']} | {d['기각']} | {d['보류']} |")
                for i in issues:
                    dec, why = adj.get(i.get("id", ""), ("미판정", "", ""))[:2]
                    prob = re.sub(r"\s+", " ", i.get("problem", ""))
                    if len(prob) > a.max_chars:
                        prob = prob[: a.max_chars] + "…"
                    detail.append(f"| {i.get('id', '')} | {i.get('severity', '')} | {i.get('section', '')} | {prob} | {dec} | {why} |")
            lines += ["", "| id | 심각도 | 위치 | 지적 | 판정 | 반영·근거 |", "|----|--------|------|------|------|-----------|"] + detail + [""]

    for label, versions in (("1차 계획", plans), ("Tech Spec", specs + ([run / "spec.md"] if (run / "spec.md").exists() and specs else []))):
        for prev, cur in zip(versions, versions[1:]):
            rows = section_changes(prev.read_text(encoding="utf-8"), cur.read_text(encoding="utf-8"))
            if not rows:
                continue
            name_b = "최종" if cur.name == "spec.md" else cur.stem.split("-")[1]
            lines += [f"## {label} {prev.stem.split('-')[1]} → {name_b} 변경 섹션", "",
                      "| 섹션 | 변경 | 줄 수 |", "|------|------|-------|"] + rows + [""]

    dest = run / "briefing.md"
    head = ""
    if dest.exists() and a.keep_narrative:
        old = dest.read_text(encoding="utf-8")
        m = re.search(r"(## 요약\n.*?)(?=\n## 흐름)", old, flags=re.S)
        head = m.group(1).rstrip() + "\n\n" if m else ""
    text = "\n".join(lines)
    if head:
        text = text.replace("## 흐름", head + "## 흐름", 1)
    dest.write_text(text + "\n", encoding="utf-8")
    out({"briefing": str(dest), "plan_versions": [p.name for p in plans], "spec_versions": [p.name for p in specs],
         "undecided_issues": sum(1 for l in lines if "| 미판정 |" in l)})
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("slug"); s.add_argument("--title", required=True); s.set_defaults(func=cmd_init)
    s = sub.add_parser("link-research"); s.add_argument("run_dir"); s.add_argument("research_run"); s.set_defaults(func=cmd_link_research)
    s = sub.add_parser("lint"); s.add_argument("run_dir"); s.set_defaults(func=cmd_lint)
    s = sub.add_parser("render"); s.add_argument("run_dir")
    s.add_argument("--round", type=int, default=None, help="메타 줄에 보일 리뷰 라운드, 기본 run.json의 review_round")
    s.add_argument("--src", default="", help="run_dir 기준 원본(md), 기본 spec.md")
    s.add_argument("--out", default="", help="run_dir 기준 출력(html), 기본 spec.html")
    s.add_argument("--label", default="", help="메타 줄 맨 앞 칩(예: 초안)"); s.set_defaults(func=cmd_render)
    s = sub.add_parser("set-final"); s.add_argument("run_dir"); s.add_argument("--notion", required=True); s.set_defaults(func=cmd_set_final)
    s = sub.add_parser("snapshot"); s.add_argument("run_dir"); s.add_argument("--round", type=int, default=None)
    s.add_argument("--plan", action="store_true", help="plan.md → history/plan-vN.md")
    s.add_argument("--draft", action="store_true", help="리뷰와 무관한 보관: spec.md → history/draft-<시각>.md")
    s.set_defaults(func=cmd_snapshot)
    s = sub.add_parser("briefing"); s.add_argument("run_dir"); s.add_argument("--max-chars", type=int, default=260)
    s.add_argument("--keep-narrative", action="store_true", help="기존 briefing.md의 '## 요약' 절을 보존")
    s.set_defaults(func=cmd_briefing)
    s = sub.add_parser("diff"); s.add_argument("run_dir"); s.add_argument("--round", type=int, required=True); s.set_defaults(func=cmd_diff)
    s = sub.add_parser("reviews"); s.add_argument("run_dir"); s.add_argument("--stage", choices=["plan", "spec"], required=True)
    s.add_argument("--round", type=int, required=True); s.set_defaults(func=cmd_reviews)
    a = p.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
