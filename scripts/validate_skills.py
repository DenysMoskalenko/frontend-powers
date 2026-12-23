#!/usr/bin/env python3
"""Validate every skills/*/SKILL.md against the frontend-powers house rules (AGENTS.md).

Stdlib only, Python 3.11+. Prints `file:line: LEVEL: message`.
Exit 1 if any ERROR was found; warnings alone exit 0.

Skills:
- frontmatter parses and uses only the three allowed keys with a quoted `metadata.version`; `name`
  matches its directory; the description is double-quoted, at most 75 words and free of forbidden
  characters; the summed description length; line and word budgets; the scope block;
- no skill README.md or scripts/, no SKILL.md outside skills/*/, no build output inside skills/;
- reference depth and TOCs, no reference-to-reference links, the `## References` index, and every
  file it names exists (dotfiles such as .DS_Store are ignored);
- fence tags in the allowed set, no JSX under a `ts` tag, no indented `ts` or `tsx` fence;
- no repository plumbing and no out-of-stack terms in skill text or in the template's AGENTS.md
  and README.md;
- agents/openai.yaml presence; evals/<skill>.md presence and format; equal versions in every
  plugin manifest.

Scaffold and add-on packages: the scaffold's package.json parses, pins pnpm and Node exactly in
`devEngines`, and lists exactly the packages of STACK.md's `## Scaffold packages`, each an exact
version inside its range; every entry there and in `## Add-on packages` is a major range (`"26"`, or
`"0.55"` for a 0.x package); no add-on is already in the scaffold.

Exact pins: every copy under skills/ of what stays exact equals its pin. Those are
- the scaffold's `devEngines` pnpm and Node versions, found as `pnpm@`, `pnpm <x.y.z>`, `node:<v>`,
  `PNPM_VERSION:`, a `devEngines` copy, a table row `| pnpm | x.y.z |`, a YAML `name:` with its
  `version:`, or a bare version after the word pnpm or node in the same sentence;
- the image tags (Playwright against the scaffold's `@playwright/test`; Caddy and the add-ons'
  Keycloak and Centrifugo services against STACK.md's container-images line), as `<image>:<tag>` or
  a digest pin with the tag in a comment.
Package versions are not checked: skill text names majors, and a version noted where a fact was
measured (`on i18next 27.2.2`) is a record, not a pin. pnpm-lock.yaml and the first cell of a row
under a `Prior-version` heading are skipped. A finding names the version found and the pin.

Browser floor: STACK.md states it as one `build.target` list, and a STACK.md without it is an error.
Every `chrome<N>`, `edge<N>`, `firefox<N>`, `safari<N.N>` or `ios<N.N>` token in any file under
skills/ (the template's vite.config.ts included) must equal it, as must a prose version
(`Firefox <N> and Safari <N.N>`) in a markdown sentence or table cell that contains the word floor.
Skipped: a version the clause before it marks as a feature's (`needs`, `from`, `since`, `first`,
`before`, `until`, `in`, `lacks` and similar: "`URL.parse` needs Safari 18"), and the first cell of a
row under a `Prior-version` heading.

--strict makes a missing eval file an error; --json emits findings as JSON; --base REF fails when a
skill changed since REF without a `metadata.version` bump, when skills/ changed without a plugin
version bump, and when a skill or plugin version moved backwards.

Usage:
    python3 scripts/validate_skills.py [--json] [--strict] [--base REF]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
STACK = ROOT / "STACK.md"
EVALS = ROOT / "evals"
SCAFFOLD_SKILL = "frontend-scaffolding"
SCAFFOLD_PACKAGE = SKILLS / SCAFFOLD_SKILL / "assets" / "app" / "package.json"
ADDON_KEYS = ("dependencies", "devDependencies")
EXACT_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
# A STACK.md range: the tested major, or for a 0.x package its minor (`"26"`, `"0.55"`).
MAJOR_RANGE_RE = re.compile(r"^(?:[1-9]\d*|0\.[1-9]\d*)$")
# Rejected names that are also ordinary English words count only as code: backticked, quoted, or `name.js`.
COMMON_WORD_NAMES = {"moment", "turbo"}

EXPECTED_SKILLS = {
    "frontend-code-style",
    "frontend-project-structure",
    "tanstack-router-spa",
    "tanstack-query-api",
    "frontend-forms",
    "tailwind-base-ui",
    "frontend-testing",
    "frontend-tooling",
    "frontend-deploy",
    "frontend-scaffolding",
    "keycloak-spa-auth",
    "frontend-i18n",
    "frontend-realtime",
    "frontend-shared-packages",
}
# Should-not-load prompts may name one of these as the winner (AGENTS.md "Third-Party Skills").
THIRD_PARTY_SKILLS = {
    "vercel-react-best-practices",
    "vercel-composition-patterns",
    "web-design-guidelines",
    "frontend-design",
    "emil-design-eng",
    "pick-ui-library",
    "ask-sonner",
    "animate",
    "review-animations",
    "apple-design",
    "mobile-native",
    "modern-web-guidance",
    "writing-good-tests",
}

SCOPE_BLOCK = (
    "Names such as `apiFetch`, `ApiError`, `createAppRouter`, `renderRoute` and the `pnpm` scripts come from the "
    "frontend-scaffolding template. In a project built differently, read its own modules, helpers, scripts and "
    "libraries and use those (a helper with the same name may have another shape), and say so when it has no "
    "equivalent instead of adding one, or a package this skill assumes, unasked. Apply these rules to new code; when "
    "editing existing code, keep its public contract, structure and tuned configuration, even where a table below "
    "calls the pattern older, and report differences instead of rewriting, unless asked. The project's own plan and "
    "architecture documents win over this skill. If the project pins another major of a package than the line above, "
    "or an older minor, check the API or configuration key in the installed package before using it, follow the "
    "project and say which rules do not apply."
)

ALLOWED_KEYS = {"name", "description", "metadata"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RESERVED_IN_NAME = ("claude", "anthropic")
FORBIDDEN_IN_FRONTMATTER = "<>#"
DESCRIPTION_PREFIX = "Use when "
DESCRIPTION_MAX_WORDS = 75
DESCRIPTIONS_MAX_CHARS = 8000
SHORT_DESCRIPTION_MAX = 30

# Body budgets: (warn, error)
LINE_BUDGET = (250, 300)
WORD_BUDGET = (1500, 2000)

TS_TAGS = {"ts", "ts,verify", "ts,verify,test", "ts,ignore"}
TSX_TAGS = {"tsx", "tsx,verify", "tsx,verify,test", "tsx,ignore"}
IGNORE_TAGS = {"ts,ignore", "tsx,ignore"}
ALLOWED_FENCES = TS_TAGS | TSX_TAGS | {
    "",
    "js",
    "json",
    "jsonc",
    "yaml",
    "toml",
    "ini",
    "css",
    "html",
    "dockerfile",
    "caddyfile",
    "bash",
    "sh",
    "console",
    "text",
    "diff",
    "env",
    "markdown",
    "mermaid",
}
JSX_RE = re.compile(r"</[A-Za-z>]|/>")
INDENTED_TS_FENCE_RE = re.compile(r"^\s+```tsx?\b")

# Repository plumbing must not leak into skill text. No exemptions: a skill is read inside somebody
# else's project, where none of these exist. Lookbehinds keep `src/tmp/` and `/tmp/` legal.
REPO_PLUMBING = [
    (re.compile(r"\bSTACK\.md\b"), "STACK.md"),
    (re.compile(r"(?<![\w/.$-])evals/"), "evals/"),
    (re.compile(r"(?<![\w/.$-])tmp/"), "tmp/"),
    (re.compile(r"(?<![\w/.$-])maintenance/"), "maintenance/"),
    (re.compile(r"\b(?:validate_skills|check_snippets|build_eval_cases|summarize_evals)(?:\.py)?\b"), "repository script"),
    (re.compile(r"\bmake (?:check|validate|snippets|evals|lint)\b"), "repository make target"),
    (re.compile(r"__verify__|frontend-powers-verify|generated-by-check-snippets|\bverify (?:copy|dir)\b", re.IGNORECASE), "snippet verify copy"),
]

# Out-of-stack terms (AGENTS.md "Out-of-stack terms"). Case-sensitive where the lowercase word is
# legitimate: `stale-while-revalidate`, `@testing-library/jest-dom`, a global `jest` timer shim.
OUT_OF_STACK = [
    (re.compile(r"\bnext\.?js\b|\bnext\.config\b|\bgetServerSideProps\b|\bgetStaticProps\b|\bnext/(?:router|navigation|link|image|headers)\b", re.IGNORECASE), "Next.js"),
    (re.compile(r"\bSSR\b|(?i:server[- ]side render)"), "SSR"),
    (re.compile(r"(?i:\bserver components?\b)|\bRSC\b|[\"']use (?:server|client)[\"']"), "server components"),
    (re.compile(r"\bSWR\b|\buseSWR\b|[\"']swr[\"']"), "SWR"),
    (re.compile(r"\beslint", re.IGNORECASE), "ESLint"),
    (re.compile(r"\bprettier", re.IGNORECASE), "Prettier"),
    (re.compile(r"\bJest\b|\bjest\.(?!advanceTimersByTime\b)\w+|@jest/|\b(?:ts|babel)-jest\b|\bjest-environment|\bjest\s+--|\b(?:pnpm|npx|yarn|npm)\s+(?:exec\s+|run\s+)?jest\b|:\s*[\"']jest\b"), "Jest"),
    # The pnpm bootstrap `npm install --global pnpm@<version>` is the one npm command a skill may show.
    (re.compile(r"\bnpm\s+(?!install\s+(?:--global|-g)\s+pnpm@(?:\d[\w.-]*|\$\{?\w+\}?)(?=\s*(?:$|[`&;|)\"'#])))(?:install|i|ci|run|run-script|exec|x|add|uninstall|remove|rm|update|up|init|create|test|start|publish|link)\b|\bnpx\b"), "npm command"),
    (re.compile(r"\byarn\b", re.IGNORECASE), "yarn"),
]
# Table rows under these headings may name out-of-stack terms: Red Flags, prior-version corrections,
# and the third-party precedence table.
EXEMPT_HEADING_RE = re.compile(r"red flags|prior[- ]version|precedence", re.IGNORECASE)

# A markdown link to a .md file other than SKILL.md.
MD_LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")

# evals/<skill>.md structure (see evals/README.md).
EVAL_TRIGGERING_RE = re.compile(r"^### Triggering\s*$", re.MULTILINE)
EVAL_SHOULD_LOAD_RE = re.compile(r"^\*\*Should load\*\*\s*$", re.MULTILINE)
EVAL_SHOULD_NOT_LOAD_RE = re.compile(r"^\*\*Should not load\*\*\s*$", re.MULTILINE)
EVAL_HEADING_RE = re.compile(r"^### Eval (\d+) - \S", re.MULTILINE)
EVAL_NUMBERED_RE = re.compile(r"^\d+\. \S")
EVAL_WINNER_RE = re.compile(r"-> `([a-z0-9-]+)`")
PROBE_SPLIT_RE = re.compile(r"^### Probe \d+ - .*$", re.MULTILINE)
FIXTURE_RE = re.compile(r"^\*\*Fixture\*\*:(.*)$", re.MULTILINE)
WRONG_ANSWER_RE = re.compile(r"^\*\*Wrong answer\*\*: `.+`\s*$", re.MULTILINE)
FIXTURES = {"scaffold", "empty", "backend-repo"}

# Directories that are build output wherever they appear under skills/.
BUILD_OUTPUT = {"node_modules", "dist", "coverage", "test-results", "playwright-report", ".vite", ".wrangler", ".tanstack"}
# Not scanned for stray SKILL.md files: VCS data, installs, and gitignored local work.
SKILL_SCAN_SKIP = {".git", "node_modules", ".run", "tmp"}

# Every manifest carries the same release version; an installed plugin updates only when it changes.
MANIFESTS = (
    (ROOT / ".claude-plugin" / "plugin.json", ("version",)),
    (ROOT / ".claude-plugin" / "marketplace.json", ("version",)),
    (ROOT / ".claude-plugin" / "marketplace.json", ("metadata", "version")),
    (ROOT / ".codex-plugin" / "plugin.json", ("version",)),
    (ROOT / ".cursor-plugin" / "plugin.json", ("version",)),
)


@dataclass
class Finding:
    file: str
    line: int
    level: str
    message: str

    def render(self) -> str:
        return f"{self.file}:{self.line}: {self.level}: {self.message}"


class Report:
    def __init__(self) -> None:
        self.findings: list[Finding] = []

    def add(self, path: Path, line: int, level: str, message: str) -> None:
        try:
            rel = path.relative_to(ROOT)
        except ValueError:
            rel = path
        self.findings.append(Finding(str(rel), line, level, message))

    def error(self, path: Path, line: int, message: str) -> None:
        self.add(path, line, "ERROR", message)

    def warn(self, path: Path, line: int, message: str) -> None:
        self.add(path, line, "WARN", message)

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.level == "ERROR")


# --------------------------------------------------------------------------- YAML


def frontmatter_end(lines: list[str]) -> int | None:
    if not lines or lines[0] != "---":
        return None
    return next((i for i, ln in enumerate(lines[1:], start=1) if ln == "---"), None)


def parse_frontmatter(lines: list[str], path: Path, report: Report) -> dict[str, tuple[str, int]]:
    """Tiny YAML subset: `key: value`, quoted scalars, one nested map level.

    Returns {key: (raw_value_text, line_number)}; nested keys are `parent.child`.
    """
    if not lines or lines[0] != "---":
        report.error(path, 1, "missing YAML frontmatter (file must start with ---)")
        return {}
    end = frontmatter_end(lines)
    if end is None:
        report.error(path, 1, "frontmatter is never closed with ---")
        return {}

    out: dict[str, tuple[str, int]] = {}
    current_parent: str | None = None
    for idx in range(1, end):
        lineno = idx + 1
        raw = lines[idx]
        if not raw.strip():
            continue
        bad = sorted({c for c in FORBIDDEN_IN_FRONTMATTER if c in raw})
        if bad:
            report.error(path, lineno, f"frontmatter must not contain {' '.join(repr(c) for c in bad)}")
        if raw[:1].isspace():
            if current_parent is None:
                report.error(path, lineno, f"indented line has no parent key: {raw.strip()!r}")
            elif ":" not in raw:
                report.error(path, lineno, f"unparseable nested frontmatter line: {raw.strip()!r}")
            else:
                child, _, value = raw.strip().partition(":")
                out[f"{current_parent}.{child.strip()}"] = (value.strip(), lineno)
            continue
        if ":" not in raw:
            report.error(path, lineno, f"unparseable frontmatter line: {raw.strip()!r}")
            continue
        key, _, value = raw.partition(":")
        key, value = key.strip(), value.strip()
        if key in out:
            report.error(path, lineno, f"duplicate frontmatter key {key!r}")
        out[key] = (value, lineno)
        current_parent = key if value == "" else None
    return out


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def yaml_value(text: str, key: str) -> str | None:
    """The scalar of the first `key:` line at any indentation (enough for agents/openai.yaml)."""
    m = re.search(rf"^\s*{re.escape(key)}:\s*(.*?)\s*$", text, re.MULTILINE)
    return unquote(m.group(1)) if m else None


# --------------------------------------------------------------------------- checks


def check_frontmatter(skill_dir: Path, path: Path, fm: dict[str, tuple[str, int]], report: Report) -> str:
    """Returns the description text ("" if absent)."""
    for key in sorted({key for key in fm if "." not in key} - ALLOWED_KEYS):
        report.error(path, fm[key][1], f"unknown frontmatter key {key!r} (allowed: {', '.join(sorted(ALLOWED_KEYS))})")
    for key in sorted(k for k in fm if "." in k and k != "metadata.version"):
        report.error(path, fm[key][1], f"unknown frontmatter key {key!r} (metadata holds only version)")

    version = fm.get("metadata.version")
    if version is None or not unquote(version[0]):
        report.error(path, fm["metadata"][1] if "metadata" in fm else 1, "frontmatter needs `metadata:` with a `version:` line")
    elif not (version[0].startswith('"') and version[0].endswith('"') and len(version[0]) >= 2):
        report.error(path, version[1], 'metadata.version must be quoted, e.g. version: "0.1.0"')

    if "name" not in fm:
        report.error(path, 1, "frontmatter is missing required key 'name'")
    else:
        raw, lineno = fm["name"]
        name = unquote(raw)
        if not NAME_RE.match(name):
            report.error(path, lineno, f"name {name!r} must match ^[a-z0-9]+(-[a-z0-9]+)*$")
        if len(name) > 64:
            report.error(path, lineno, f"name is {len(name)} chars, max 64")
        if name != skill_dir.name:
            report.error(path, lineno, f"name {name!r} must equal the directory name {skill_dir.name!r}")
        for reserved in RESERVED_IN_NAME:
            if reserved in name.lower():
                report.error(path, lineno, f"name must not contain the reserved word {reserved!r}")

    if "description" not in fm:
        report.error(path, 1, "frontmatter is missing required key 'description'")
        return ""
    raw, lineno = fm["description"]
    if not (len(raw) >= 2 and raw.startswith('"') and raw.endswith('"')):
        report.error(path, lineno, "description must be a double-quoted YAML scalar")
    text = unquote(raw)
    if not 1 <= len(text) <= 1024:
        report.error(path, lineno, f"description is {len(text)} chars, must be 1-1024")
    if not text.startswith(DESCRIPTION_PREFIX):
        report.error(path, lineno, f'description must start with "{DESCRIPTION_PREFIX}"')
    n_words = len(text.split())
    if n_words > DESCRIPTION_MAX_WORDS:
        report.error(path, lineno, f"description is {n_words} words, max {DESCRIPTION_MAX_WORDS}")
    return text


def check_budgets(path: Path, lines: list[str], body_start: int, report: Report) -> None:
    body = lines[body_start:]
    n_lines = len(body)
    n_words = len(" ".join(body).split())
    warn_l, err_l = LINE_BUDGET
    warn_w, err_w = WORD_BUDGET
    if n_lines > err_l:
        report.error(path, body_start + 1, f"body is {n_lines} lines, hard cap {err_l}")
    elif n_lines > warn_l:
        report.warn(path, body_start + 1, f"body is {n_lines} lines, target {warn_l}")
    if n_words > err_w:
        report.error(path, body_start + 1, f"body is {n_words} words, hard cap {err_w}")
    elif n_words > warn_w:
        report.warn(path, body_start + 1, f"body is {n_words} words, target {warn_w}")


def check_scope_block(skill_dir: Path, path: Path, lines: list[str], body_start: int, report: Report) -> None:
    if skill_dir.name == SCAFFOLD_SKILL:
        return
    body = lines[body_start:]
    first_section = next((i for i, ln in enumerate(body) if ln.startswith("## ")), len(body))
    if SCOPE_BLOCK not in (ln.strip() for ln in body[:first_section]):
        report.error(path, body_start + 1, "missing the scope block (AGENTS.md 'Scope block'), verbatim on one line after the version pin and before the first ## section")


def check_text(path: Path, lines: list[str], report: Report) -> None:
    """Fence tags, JSX under a ts tag, repository plumbing, and out-of-stack terms, in one pass."""
    tag: str | None = None
    exempt_table = False
    for idx, raw in enumerate(lines, start=1):
        if INDENTED_TS_FENCE_RE.match(raw):
            report.error(path, idx, "indented ts or tsx fence: un-indent it, the snippet check skips indented fences")
        if raw.startswith("```"):
            if tag is None:
                tag = raw[3:].strip()
                if tag not in ALLOWED_FENCES:
                    report.error(path, idx, f"fence tag ```{tag} is not in the allowed set")
            else:
                tag = None
            continue
        if tag is None and raw.startswith("#"):
            exempt_table = bool(EXEMPT_HEADING_RE.search(raw))
        for pattern, label in REPO_PLUMBING:
            if pattern.search(raw):
                report.error(path, idx, f"skill text must not mention repository plumbing ({label})")
        if tag in TS_TAGS and tag not in IGNORE_TAGS and JSX_RE.search(raw):
            report.error(path, idx, f"JSX under a ```{tag} fence; use the tsx tag")
        if tag in IGNORE_TAGS or (tag is None and exempt_table and raw.lstrip().startswith("|")):
            continue
        for pattern, label in OUT_OF_STACK:
            if m := pattern.search(raw):
                report.error(path, idx, f"out-of-stack term {m.group(0)!r} ({label}); allowed only in a Red Flags row, a prior-version table, the precedence table, or an ignore fence")
    if tag is not None:
        report.error(path, len(lines), "unclosed code fence")


def check_reference_links(path: Path, lines: list[str], report: Report) -> None:
    """A references/*.md may link to SKILL.md or to itself; never to another reference."""
    for idx, raw in enumerate(lines, start=1):
        for target in MD_LINK_RE.findall(raw):
            if "://" in target or target.endswith("SKILL.md"):
                continue
            if target.endswith(".md"):
                report.error(path, idx, f"reference links to another file {target!r}; SKILL.md is the only index")


def check_references(skill_dir: Path, skill_md: Path, body: str, report: Report) -> None:
    refs = skill_dir / "references"
    if not refs.is_dir():
        return
    index = re.search(r"^## References\s*$(.*?)(?=^## |\Z)", body, re.MULTILINE | re.DOTALL)
    if index is None:
        report.error(skill_md, 1, "references/ exists but SKILL.md has no '## References' index")
    else:
        for name in sorted(set(re.findall(r"references/([\w.-]+)", index.group(1)))):
            if not (refs / name).is_file():
                report.error(skill_md, 1, f"## References names references/{name}, which does not exist")
    # Dotfiles such as macOS .DS_Store are not content.
    for item in sorted(p for p in refs.rglob("*") if not any(part.startswith(".") for part in p.relative_to(refs).parts)):
        rel = item.relative_to(refs)
        if len(rel.parts) > 1:
            report.error(item, 1, f"references/ must be one level deep, found {rel.as_posix()!r}")
            continue
        if item.is_dir():
            report.error(item, 1, f"references/ must contain files only, found directory {rel.as_posix()!r}")
            continue
        if f"references/{item.name}" not in body:
            report.error(skill_md, 1, f"## References has no line for references/{item.name}")
        if item.suffix != ".md":
            continue
        lines = item.read_text(encoding="utf-8").splitlines()
        check_text(item, lines, report)
        check_reference_links(item, lines, report)
        if len(lines) <= 100:
            continue
        head = lines[:20]
        has_heading = any(ln.startswith("#") and re.search(r"contents|toc", ln, re.IGNORECASE) for ln in head)
        link_list = sum(1 for ln in head if re.match(r"^\s*[-*] \[[^\]]+\]\(#[^)]+\)", ln))
        if not has_heading and link_list < 3:
            report.error(item, 1, f"reference is {len(lines)} lines (>100) and needs a TOC in the first 20 lines (a Contents heading or a list of anchor links)")


def check_openai_yaml(skill_dir: Path, report: Report) -> None:
    path = skill_dir / "agents" / "openai.yaml"
    if not path.is_file():
        report.error(path, 1, "missing agents/openai.yaml (Codex per-skill metadata)")
        return
    text = path.read_text(encoding="utf-8")
    for key in ("display_name", "short_description", "allow_implicit_invocation"):
        if not yaml_value(text, key):
            report.error(path, 1, f"agents/openai.yaml needs {key}")
    short = yaml_value(text, "short_description")
    if short and len(short) > SHORT_DESCRIPTION_MAX:
        report.error(path, 1, f"short_description is {len(short)} chars, max {SHORT_DESCRIPTION_MAX}")


def check_eval_file(path: Path, skill: str, report: Report) -> None:
    """The exact format in evals/README.md, so ownership tests are machine-checkable."""
    text = path.read_text(encoding="utf-8")
    if not EVAL_TRIGGERING_RE.search(text):
        report.error(path, 1, "missing '### Triggering' heading")
        return
    lines = text.splitlines()

    def numbered_after(marker: re.Pattern[str]) -> list[tuple[int, str]]:
        m = marker.search(text)
        if m is None:
            return []
        start = text[: m.start()].count("\n") + 1
        items: list[tuple[int, str]] = []
        for lineno in range(start + 1, len(lines) + 1):
            ln = lines[lineno - 1]
            if ln.startswith("#") or ln.startswith("**"):
                break
            if EVAL_NUMBERED_RE.match(ln):
                items.append((lineno, ln))
        return items

    if not EVAL_SHOULD_LOAD_RE.search(text):
        report.error(path, 1, "missing '**Should load**' block")
    elif len(numbered_after(EVAL_SHOULD_LOAD_RE)) < 5:
        report.error(path, 1, "'**Should load**' needs at least five numbered prompts")
    if not EVAL_SHOULD_NOT_LOAD_RE.search(text):
        report.error(path, 1, "missing '**Should not load**' block")
    else:
        items = numbered_after(EVAL_SHOULD_NOT_LOAD_RE)
        if len(items) < 5:
            report.error(path, 1, "'**Should not load**' needs at least five numbered prompts")
        for lineno, ln in items:
            m = EVAL_WINNER_RE.search(ln)
            if not m:
                report.error(path, lineno, "should-not-load prompt must end with '-> `<skill-that-should-win>`'")
            elif m.group(1) == skill or m.group(1) not in EXPECTED_SKILLS | THIRD_PARTY_SKILLS:
                report.error(path, lineno, f"winner {m.group(1)!r} must be a sibling skill or a third-party skill from AGENTS.md")

    evals = EVAL_HEADING_RE.findall(text)
    if len(evals) < 3:
        report.error(path, 1, f"needs at least three '### Eval N - <name>' blocks, found {len(evals)}")
    eval_part = PROBE_SPLIT_RE.split(text)[0]
    if late := EVAL_HEADING_RE.search(text, len(eval_part)):
        lineno = text[: late.start()].count("\n") + 1
        report.error(path, lineno, "an Eval block after the first Probe is never generated; move it above Probe 1")
    for n, section in enumerate(re.split(r"^### Eval \d+ - .*$", eval_part, flags=re.MULTILINE)[1:], start=1):
        for label in ("**Prompt**:", "**Must produce**:", "**Must not produce**:"):
            if label not in section:
                report.error(path, 1, f"Eval {n} is missing the {label!r} line")
    for n, section in enumerate(PROBE_SPLIT_RE.split(text)[1:], start=1):
        if "**Prompt**:" not in section:
            report.error(path, 1, f"Probe {n} is missing the '**Prompt**:' line")
        if not WRONG_ANSWER_RE.search(section):
            report.error(path, 1, f"Probe {n} needs a '**Wrong answer**: `<regex>`' line")
    for m in FIXTURE_RE.finditer(text):
        if m.group(1).strip() not in FIXTURES:
            report.error(path, text[: m.start()].count("\n") + 1, f"**Fixture** must be one of {sorted(FIXTURES)}")


def validate_skill(skill_dir: Path, report: Report, strict: bool) -> str:
    """Returns the skill's description text."""
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        report.error(skill_dir, 1, "skill directory has no SKILL.md")
        return ""
    if skill_dir.name not in EXPECTED_SKILLS:
        report.error(skill_dir, 1, f"{skill_dir.name!r} is not one of the fourteen skills listed in AGENTS.md")

    lines = skill_md.read_text(encoding="utf-8").splitlines()
    fm = parse_frontmatter(lines, skill_md, report)
    description = check_frontmatter(skill_dir, skill_md, fm, report)
    end = frontmatter_end(lines)
    body_start = end + 1 if end is not None else 0

    check_budgets(skill_md, lines, body_start, report)
    check_scope_block(skill_dir, skill_md, lines, body_start, report)
    check_text(skill_md, lines, report)
    check_references(skill_dir, skill_md, "\n".join(lines[body_start:]), report)
    check_openai_yaml(skill_dir, report)

    if (skill_dir / "README.md").exists():
        report.error(skill_dir / "README.md", 1, "a skill directory must not contain a README.md")
    if (skill_dir / "scripts").exists():
        report.error(skill_dir / "scripts", 1, "skills ship instructions, not scripts: no scripts/ inside a skill")
    if (skill_dir / "reference").is_dir():
        report.error(skill_dir / "reference", 1, "supporting material goes in 'references/' (plural), not 'reference/'")
    for dirpath, dirnames, _ in os.walk(skill_dir):
        for name in sorted(BUILD_OUTPUT & set(dirnames)):
            dirnames.remove(name)
            report.error(Path(dirpath) / name, 1, "build output inside skills/: local plugin installs copy it; delete it")

    eval_file = EVALS / f"{skill_dir.name}.md"
    if not eval_file.is_file():
        level = report.error if strict else report.warn
        level(eval_file, 1, f"missing evaluation scenarios for {skill_dir.name} (see evals/README.md)")
    else:
        check_eval_file(eval_file, skill_dir.name, report)
    return description


def check_stray_skill_files(report: Report) -> None:
    """`npx skills add` and Cursor discover a SKILL.md anywhere, so only skills/<name>/SKILL.md may exist."""
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKILL_SCAN_SKIP]
        path = Path(dirpath) / "SKILL.md"
        if "SKILL.md" in filenames and path.parent.parent != SKILLS:
            report.error(path, 1, "SKILL.md outside skills/<name>/ is discovered and installed as a skill; remove or rename it")


# --------------------------------------------------------------------------- STACK.md package blocks


def fenced_block_after(path: Path, heading_re: str) -> tuple[str, int] | None:
    """The first fenced block after a heading: (text, line of its first content line)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((i for i, ln in enumerate(lines) if re.match(heading_re, ln)), None)
    if start is None:
        return None
    open_idx = next((i for i in range(start + 1, len(lines)) if lines[i].startswith(("```", "#"))), None)
    if open_idx is None or lines[open_idx].startswith("#"):
        return None
    close_idx = next((i for i in range(open_idx + 1, len(lines)) if lines[i].startswith("```")), None)
    if close_idx is None:
        return None
    return "\n".join(lines[open_idx + 1 : close_idx]), open_idx + 2


def range_block(report: Report, heading: str) -> tuple[dict[str, dict[str, str]], Callable[[str], int]] | None:
    """A STACK.md JSON block of major ranges (`"26"`, `"0.55"`) by dependency key; errors go to the report."""
    block = fenced_block_after(STACK, rf"^##\s+{re.escape(heading)}\s*$")
    if block is None:
        report.error(STACK, 1, f"no fenced JSON block under '## {heading}'")
        return None
    text, line0 = block
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        report.error(STACK, line0 + exc.lineno - 1, f"the '## {heading}' block is not valid JSON: {exc.msg}")
        return None
    if not isinstance(data, dict):
        report.error(STACK, line0, f"the '## {heading}' block must be a JSON object")
        return None
    lines = text.splitlines()

    def line_of(name: str) -> int:
        return line0 + next((i for i, ln in enumerate(lines) if f'"{name}"' in ln), 0)

    ranges: dict[str, dict[str, str]] = {}
    for key in sorted(data.keys() - set(ADDON_KEYS)):
        report.error(STACK, line_of(key), f"'## {heading}' may hold only {' and '.join(ADDON_KEYS)}, not {key!r}")
    for key in ADDON_KEYS:
        packages = data.get(key, {})
        if not isinstance(packages, dict):
            report.error(STACK, line_of(key), f"'## {heading}' {key} must map package names to major ranges")
            continue
        ranges[key] = {}
        for name, version in packages.items():
            if isinstance(version, str) and MAJOR_RANGE_RE.match(version):
                ranges[key][name] = version
            else:
                report.error(STACK, line_of(name), f'{name}: {json.dumps(version)} is not a major range such as "26" or "0.55"')
    return ranges, line_of


def major_of(version: str) -> str:
    """`19.3.1` -> `19`, `0.5.11` -> `0.5`: the part a release within the range keeps."""
    major, minor = version.split(".")[:2]
    return f"0.{minor}" if major == "0" else major


def check_scaffold_packages(report: Report) -> None:
    """The scaffold's package.json is readable, pins pnpm and Node, and its dependencies are STACK.md's picks at their majors."""
    package = scaffold_package()
    if not package:
        report.error(SCAFFOLD_PACKAGE, 1, "missing or not a valid JSON object; it holds the exact versions every gate ran on")
        return
    engines = package.get("devEngines")
    for key, name in (("packageManager", "pnpm"), ("runtime", "node")):
        entry = engines.get(key) if isinstance(engines, dict) else None
        if not (isinstance(entry, dict) and entry.get("name") == name):
            report.error(SCAFFOLD_PACKAGE, 1, f"devEngines.{key} must name {name}")
        elif not (isinstance(entry.get("version"), str) and EXACT_VERSION_RE.match(entry["version"])):
            report.error(SCAFFOLD_PACKAGE, 1, f"devEngines.{key} needs an exact version")
    if not STACK.is_file() or (parsed := range_block(report, "Scaffold packages")) is None:
        return
    ranges, line_of = parsed
    for key, wanted in ranges.items():
        got = package.get(key, {})
        if not isinstance(got, dict):
            report.error(SCAFFOLD_PACKAGE, 1, f"{key} must map package names to versions")
            continue
        for name in sorted(got.keys() - wanted.keys()):
            report.error(SCAFFOLD_PACKAGE, 1, f"{key} {name} is not in STACK.md's '## Scaffold packages'; record the pick there first")
        for name in sorted(wanted.keys() - got.keys()):
            report.error(STACK, line_of(name), f"{name} is not in the scaffold's {key}")
        for name in sorted(wanted.keys() & got.keys()):
            version = got[name]
            if not (isinstance(version, str) and EXACT_VERSION_RE.match(version)):
                report.error(SCAFFOLD_PACKAGE, 1, f"{key} {name}: {json.dumps(version)} is not an exact version")
            elif major_of(version) != wanted[name]:
                report.error(SCAFFOLD_PACKAGE, 1, f"{key} {name} {version} is outside STACK.md's range {json.dumps(wanted[name])}; a new major is recorded there first")


def check_addon_block(report: Report) -> None:
    """STACK.md's `## Add-on packages`: major ranges for packages the scaffold does not install."""
    if not STACK.is_file() or (parsed := range_block(report, "Add-on packages")) is None:
        return
    ranges, line_of = parsed
    package = scaffold_package()
    baseline = {name for key in ADDON_KEYS if isinstance(package.get(key), dict) for name in package[key]}
    for packages in ranges.values():
        for name in sorted(packages.keys() & baseline):
            report.error(STACK, line_of(name), f"add-on {name} is already in the scaffold's package.json")


def rejected_terms() -> list[tuple[re.Pattern[str], str]]:
    """Backticked names in the first column of STACK.md's `## Rejected` table, as one pattern."""
    if not STACK.is_file():
        return []
    names: list[str] = []
    inside = False
    for ln in STACK.read_text(encoding="utf-8").splitlines():
        if ln.startswith("## "):
            inside = ln.strip() == "## Rejected"
        elif inside and ln.startswith("|"):
            names += re.findall(r"`([^`]+)`", ln.split("|")[1])
    terms: list[tuple[re.Pattern[str], str]] = []
    plain = "|".join(re.escape(n) for n in sorted(set(names) - COMMON_WORD_NAMES, key=len, reverse=True))
    if plain:
        terms.append((re.compile(rf"(?<![\w@/-])(?:{plain})(?![\w-])", re.IGNORECASE), "rejected in STACK.md"))
    for name in sorted(set(names) & COMMON_WORD_NAMES):
        n = re.escape(name)
        terms.append((re.compile(rf"(?<=[`'\"]){n}(?=[`'\"/])|(?<![\w@/-]){n}\.js\b", re.IGNORECASE), "rejected in STACK.md"))
    return terms


# --------------------------------------------------------------------------- release versions


def manifest_version(text: str, keys: tuple[str, ...]) -> str | None:
    value = json.loads(text)
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, str) else None


def check_manifest_versions(report: Report) -> None:
    seen: dict[str, list[str]] = {}
    for path, keys in MANIFESTS:
        if not path.is_file():
            report.error(path, 1, "plugin manifest is missing")
            continue
        version = manifest_version(path.read_text(encoding="utf-8"), keys)
        if version is None:
            report.error(path, 1, f"no version at {'.'.join(keys)}")
            continue
        seen.setdefault(version, []).append(f"{path.relative_to(ROOT)}:{'.'.join(keys)}")
    if len(seen) > 1:
        report.error(ROOT / ".claude-plugin" / "plugin.json", 1, f"manifest versions disagree: {seen}")
    codex = ROOT / ".codex-plugin" / "plugin.json"
    if codex.is_file():
        short = json.loads(codex.read_text(encoding="utf-8")).get("interface", {}).get("shortDescription", "")
        if len(short) > SHORT_DESCRIPTION_MAX:
            report.error(codex, 1, f"interface.shortDescription is {len(short)} chars, max {SHORT_DESCRIPTION_MAX}")


def git_show(ref: str, rel: str) -> str | None:
    result = subprocess.run(["git", "show", f"{ref}:{rel}"], cwd=ROOT, capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else None


def skill_version(text: str) -> str | None:
    fm = parse_frontmatter(text.splitlines(), ROOT, Report())
    return unquote(fm["metadata.version"][0]) if "metadata.version" in fm else None


def version_key(version: str) -> tuple[int, ...] | None:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)$", version)
    return tuple(int(n) for n in m.groups()) if m else None


def moved_backwards(before: str | None, after: str | None) -> bool:
    old, new = version_key(before or ""), version_key(after or "")
    return old is not None and new is not None and new < old


def check_version_bumps(report: Report, base: str) -> None:
    """A change under skills/<name>/ must bump that skill's metadata.version and the plugin version; no version moves back."""
    diff = subprocess.run(["git", "diff", "--name-only", base, "--", "skills/"], cwd=ROOT, capture_output=True, text=True)
    if diff.returncode != 0:
        report.error(ROOT, 1, f"git diff against {base!r} failed: {diff.stderr.strip()}")
        return
    changed = sorted({Path(p).parts[1] for p in diff.stdout.split() if len(Path(p).parts) > 2})
    for name in changed:
        rel = f"skills/{name}/SKILL.md"
        old = git_show(base, rel)
        path = ROOT / rel
        if old is None or not path.is_file():
            continue
        before, after = skill_version(old), skill_version(path.read_text(encoding="utf-8"))
        if before is not None and before == after:
            report.error(path, 1, f"skills/{name}/ changed since {base} but metadata.version is still {after!r}")
        elif moved_backwards(before, after):
            report.error(path, 1, f"metadata.version moved backwards since {base}: {before} -> {after}")
    rel = ".claude-plugin/plugin.json"
    old = git_show(base, rel)
    if old is None or not (ROOT / rel).is_file():
        return
    before, after = manifest_version(old, ("version",)), manifest_version((ROOT / rel).read_text(encoding="utf-8"), ("version",))
    if changed and before == after:
        report.error(ROOT / rel, 1, f"skills/ changed since {base} but the plugin version did not: installed plugins update only on a version change")
    elif moved_backwards(before, after):
        report.error(ROOT / rel, 1, f"the plugin version moved backwards since {base}: {before} -> {after}")


# --------------------------------------------------------------------------- copies of pinned versions


VERSION_COPY_SKIP_FILES = {"pnpm-lock.yaml"}  # --frozen-lockfile keeps the lockfile in step with package.json
SEMVER = r"(\d+\.\d+\.\d+(?:-(?:alpha|beta|rc|next|canary)[\w.]*)?)(?![\w.]*\d)"
ENGINE_VERSION_RE = re.compile(rf"\b(pnpm|node)[_-]version\b[\"']?\s*[:=]\s*[\"']?v?{SEMVER}", re.IGNORECASE)
NAME_KEY_RE = re.compile(r"""["']?name["']?\s*:\s*["']?([@\w./-]+)["']?""")
VERSION_KEY_RE = re.compile(rf"""["']?version["']?\s*:\s*["']?[\^~]?v?{SEMVER}""")
VERSION_HINT_RE = re.compile(r"\d\.\d+\.\d")
# Pinned images: the template's three (node follows devEngines, playwright follows @playwright/test) and the add-ons' services.
IMAGES = ("playwright", "node", "caddy", "keycloak", "centrifugo")
# `node:26.13.1-trixie-slim`, or a digest pin with the tag in a comment: `node@sha256:<hex> # 26.13.1-trixie-slim`.
IMAGE_TAG_RE = re.compile(rf"\b({'|'.join(IMAGES)})(?::|@sha256:[0-9a-f]+[ \t]*#[ \t]*)v?{SEMVER}")


def scaffold_package() -> dict:
    """The scaffold's package.json, or {} when it is missing or not valid JSON."""
    try:
        data = json.loads(SCAFFOLD_PACKAGE.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # JSONDecodeError and UnicodeDecodeError are ValueErrors
        return {}
    return data if isinstance(data, dict) else {}


def stack_pins() -> dict[str, str]:
    """What stays exact: `pnpm` and `node` from the scaffold's `devEngines`, the Playwright image (equal to
    `@playwright/test`), and the image tags on STACK.md's container-images line."""
    pins: dict[str, str] = {}
    package = scaffold_package()
    engines = package.get("devEngines", {})
    for key, alias in (("packageManager", "pnpm"), ("runtime", "node")):
        version = engines.get(key, {}).get("version") if isinstance(engines, dict) and isinstance(engines.get(key), dict) else None
        if isinstance(version, str) and EXACT_VERSION_RE.match(version):
            pins[alias] = version
    dev = package.get("devDependencies")
    if isinstance(dev, dict) and isinstance(playwright := dev.get("@playwright/test"), str) and EXACT_VERSION_RE.match(playwright):
        pins["playwright"] = pins["@playwright/test"] = playwright
    text = STACK.read_text(encoding="utf-8") if STACK.is_file() else ""
    for image in ("caddy", "keycloak", "centrifugo"):
        if m := re.search(rf"`(?:[\w.-]+/)*{image}:v?(\d+\.\d+\.\d+)", text):
            pins[image] = m.group(1)
    return pins


def stack_package_names() -> set[str]:
    """Every package name in STACK.md's `## Scaffold packages` and `## Add-on packages` blocks; empty when unreadable."""
    names: set[str] = set()
    for heading in ("Scaffold packages", "Add-on packages"):
        block = fenced_block_after(STACK, rf"^##\s+{heading}\s*$") if STACK.is_file() else None
        try:
            data = json.loads(block[0]) if block else {}
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            names |= {name for key in ADDON_KEYS if isinstance(data.get(key), dict) for name in data[key]}
    return names


def pin_names(pins: dict[str, str]) -> str:
    return "|".join(re.escape(n) for n in sorted(pins, key=len, reverse=True))


def pin_pattern(pins: dict[str, str]) -> re.Pattern[str]:
    """`"name": "^x.y.z"`, `name: x.y.z`, `name@~x.y.z`, `name x.y.z` in prose and `| name | x.y.z |`, for every pinned name."""
    return re.compile(rf"(?<![\w@/.-])[\"'`]?({pin_names(pins)})[\"'`]?(?:\s*:\s*[\"']?|@|[ \t\u00a0]+|[ \t]*\|[ \t]*`?)[\^~]?v?{SEMVER}", re.IGNORECASE)


def canonical(name: str) -> str:
    return name.lower()


def check_version_copies(report: Report) -> None:
    """Every copy under skills/ of what stays exact (pnpm, Node, the images) equals the pin."""
    pins = stack_pins()
    if not pins:
        return
    pattern = pin_pattern(pins)
    names = pin_names(pins)
    others = "|".join(re.escape(n) for n in sorted(stack_package_names() - set(pins), key=len, reverse=True))
    package_version = re.compile(rf"(?<![\w@/.-])[\"'`]?(?:{others})[\"'`]?(?:\s*:\s*[\"']?|@|[ \t\u00a0]+)[\^~]?v?{SEMVER}") if others else None
    # A name that ends a line and a version that starts the next one: `vite` / `8.2.0`, `"vite":` / `"8.2.0"`.
    trailing_name = re.compile(rf"(?<![\w@/.-])[\"'`]?({names})[\"'`]?\s*:?\s*$", re.IGNORECASE)
    leading_version = re.compile(rf"^\s*[\"'`]?[\^~]?v?{SEMVER}")
    for dirpath, dirnames, filenames in os.walk(SKILLS):
        dirnames[:] = sorted(d for d in dirnames if d not in BUILD_OUTPUT)
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if filename in VERSION_COPY_SKIP_FILES:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            markdown = path.suffix == ".md"
            exempt = fenced = False
            named: tuple[str, int] | None = None  # a `name:` key whose `version:` may follow
            prev = ""
            for idx, raw in enumerate(lines, start=1):
                if markdown and raw.startswith("```"):
                    fenced = not fenced
                elif markdown and not fenced and raw.startswith("#"):
                    exempt = bool(re.search(r"prior[- ]version", raw, re.IGNORECASE))
                # A prior-version row's first cell is what older examples write; the rest is current.
                text = "|".join(raw.split("|")[2:]) if exempt and raw.lstrip().startswith("|") else raw
                if (m := NAME_KEY_RE.search(text)) and canonical(m.group(1)) in pins:
                    named = (canonical(m.group(1)), idx)
                before, prev = prev, text
                if not VERSION_HINT_RE.search(text):
                    continue
                found = [(canonical(m.group(1)), m.group(2)) for m in pattern.finditer(text)]
                found += [(m.group(1).lower(), m.group(2)) for regex in (ENGINE_VERSION_RE, IMAGE_TAG_RE) for m in regex.finditer(text)]
                if (m := leading_version.match(text)) and (t := trailing_name.search(before)):
                    found.append((canonical(t.group(1)), m.group(1)))
                if named and idx - named[1] <= 3 and (m := VERSION_KEY_RE.search(text)):
                    found.append((named[0], m.group(1)))
                    named = None
                # A bare `switches to 12.21.0` or `prints v26.13.1` after the word pnpm or node in the same sentence,
                # same major, unclaimed; `node is replaced. Keycloak 26.4.0` is another product.
                claimed = {version for _, version in found}
                if package_version:
                    claimed |= {m.group(1) for m in package_version.finditer(before + " " + text)}
                joined = before + " " + text
                for alias in ("pnpm", "node"):
                    major = pins.get(alias, "").split(".")[0]
                    if major:
                        bare = rf"(?<![\w/.-]){alias}\b(?:[^|\n.]|\.(?!\s)){{0,40}}?(?<![\d.])v?({major}\.\d+\.\d+)(?![\w.]*\d)"
                        found += [
                            (alias, m.group(1))
                            for m in re.finditer(bare, joined, re.IGNORECASE)
                            if m.start(1) > len(before) and m.group(1) not in claimed
                        ]
                for name, version in dict.fromkeys(found):
                    if name in pins and version != pins[name]:
                        report.error(path, idx, f"stale version: {name} {version}, but the pin is {pins[name]}")


# --------------------------------------------------------------------------- browser floor

# STACK.md states the floor once as a `build.target` list: `["chrome125", "edge125", "firefox128", "safari17.5"]`.
FLOOR_LIST_RE = re.compile(r"\[\s*\"(?:chrome|edge|firefox|safari)[\d.]+\"(?:\s*,\s*\"(?:chrome|edge|firefox|safari|ios)[\d.]+\")*\s*\]")
# A `build.target` token anywhere under skills/; `ios` follows Safari's version.
FLOOR_TOKEN_RE = re.compile(r"(?<![\w.-])(chrome|edge|firefox|safari|ios)(\d+(?:\.\d+)?)(?![\w]|\.\d)")
FLOOR_PROSE_RE = re.compile(r"\b(Chrome|Edge|Firefox|Safari) (\d+(?:\.\d+)?)(?![\w]|\.\d)")
# Before the version in its clause, these words mark a feature's version (`URL.parse` needs Safari 18), not the floor.
FEATURE_VERSION_RE = re.compile(r"\b(?:needs?|needed|requires?|from|since|first|before|after|until|shipped|reach(?:es|ed)?|added|introduced|supports?|supported|lacks?)\b|\bin\s*$", re.IGNORECASE)
CLAUSE_START_RE = re.compile(r"[;:()]")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z`*])")


def stack_floor() -> dict[str, str]:
    """`{"chrome": "125", ...}` from the first `build.target` list in STACK.md; empty when there is none."""
    text = STACK.read_text(encoding="utf-8") if STACK.is_file() else ""
    m = FLOOR_LIST_RE.search(text)
    if not m:
        return {}
    floor = {b: v for b, v in FLOOR_TOKEN_RE.findall(m.group(0))}
    if "safari" in floor:
        floor.setdefault("ios", floor["safari"])
    return floor


def floor_units(lines: list[str]) -> list[list[tuple[int, str]]]:
    """Prose units outside fences: a paragraph's lines, or one table cell. Prior-version first cells are left out."""
    units: list[list[tuple[int, str]]] = []
    paragraph: list[tuple[int, str]] = []
    fenced = exempt = False
    for idx, raw in enumerate(lines, start=1):
        if raw.startswith("```"):
            fenced = not fenced
            units.append(paragraph)
            paragraph = []
            continue
        if fenced:
            continue
        if raw.startswith("#"):
            exempt = bool(re.search(r"prior[- ]version", raw, re.IGNORECASE))
        if raw.lstrip().startswith("|"):
            units.append(paragraph)
            paragraph = []
            cells = raw.split("|")[2 if exempt else 1 : -1]
            units += [[(idx, cell)] for cell in cells]
        elif not raw.strip() or raw.startswith("#"):
            units.append(paragraph)
            paragraph = []
        else:
            paragraph.append((idx, raw))
    units.append(paragraph)
    return [u for u in units if u]


def check_browser_floor(report: Report) -> None:
    """Every `build.target` token and every prose floor version under skills/ equals the floor in STACK.md."""
    floor = stack_floor()
    if not floor:
        report.error(STACK, 1, 'states no browser floor: expected a build.target list such as ["chrome125", "edge125", "firefox128", "safari17.5"]')
        return
    want = ", ".join(f"{b}{v}" for b, v in floor.items() if b != "ios")
    for dirpath, dirnames, filenames in os.walk(SKILLS):
        dirnames[:] = sorted(d for d in dirnames if d not in BUILD_OUTPUT)
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if filename in VERSION_COPY_SKIP_FILES:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            markdown = path.suffix == ".md"
            exempt = fenced = False
            for idx, raw in enumerate(lines, start=1):
                if markdown and raw.startswith("```"):
                    fenced = not fenced
                elif markdown and not fenced and raw.startswith("#"):
                    exempt = bool(re.search(r"prior[- ]version", raw, re.IGNORECASE))
                text = "|".join(raw.split("|")[2:]) if exempt and raw.lstrip().startswith("|") else raw
                for browser, version in FLOOR_TOKEN_RE.findall(text):
                    if browser in floor and version != floor[browser]:
                        report.error(path, idx, f"stale browser floor: {browser}{version}, but STACK.md states {want}")
            if markdown:
                check_floor_prose(path, lines, floor, want, report)


def check_floor_prose(path: Path, lines: list[str], floor: dict[str, str], want: str, report: Report) -> None:
    """`Firefox 128 and Safari 17.5 ignore it` in a sentence about the floor; a feature's own version is skipped."""
    for unit in floor_units(lines):
        text, starts = "", []
        for idx, raw in unit:
            starts.append((len(text), idx))
            text += raw.strip() + " "
        pos = 0
        for sentence in SENTENCE_SPLIT_RE.split(text):
            begin = text.index(sentence, pos)
            pos = begin + len(sentence)
            if not re.search(r"\bfloor\b", sentence, re.IGNORECASE):
                continue
            for m in FLOOR_PROSE_RE.finditer(sentence):
                clause = CLAUSE_START_RE.split(sentence[: m.start()])[-1]
                if FEATURE_VERSION_RE.search(clause):
                    continue
                browser, version = m.group(1).lower(), m.group(2)
                if browser in floor and version != floor[browser]:
                    line = max(i for offset, i in starts if offset <= begin + m.start())
                    report.error(path, line, f"stale browser floor: {m.group(0)}, but STACK.md states {want}")


# --------------------------------------------------------------------------- main


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    parser.add_argument("--strict", action="store_true", help="treat a missing evals/<skill>.md or a missing skill as an error")
    parser.add_argument("--base", metavar="REF", help="require version bumps for skills changed since this git ref")
    args = parser.parse_args()

    report = Report()
    if not SKILLS.is_dir():
        print(f"{SKILLS}: ERROR: skills/ directory not found", file=sys.stderr)
        return 1

    OUT_OF_STACK.extend(rejected_terms())
    skill_dirs = sorted(d for d in SKILLS.iterdir() if d.is_dir() and not d.name.startswith("."))
    total = sum(len(validate_skill(d, report, args.strict)) for d in skill_dirs)
    if total >= DESCRIPTIONS_MAX_CHARS:
        report.error(SKILLS, 1, f"descriptions total {total} chars; all together must stay under {DESCRIPTIONS_MAX_CHARS}")
    for name in sorted(EXPECTED_SKILLS - {d.name for d in skill_dirs}):
        (report.error if args.strict else report.warn)(SKILLS / name, 1, f"skill {name!r} from AGENTS.md does not exist yet")
    check_stray_skill_files(report)
    check_scaffold_packages(report)
    check_addon_block(report)
    check_manifest_versions(report)
    check_version_copies(report)
    check_browser_floor(report)
    for doc in ("AGENTS.md", "README.md"):  # they ship into every new app
        path = SKILLS / SCAFFOLD_SKILL / "assets" / "app" / doc
        if path.is_file():
            check_text(path, path.read_text(encoding="utf-8").splitlines(), report)
    if args.base:
        check_version_bumps(report, args.base)

    if args.json:
        print(json.dumps([asdict(f) for f in report.findings], indent=2))
    else:
        for finding in report.findings:
            print(finding.render())
        warns = len(report.findings) - report.error_count
        print(f"\n{len(skill_dirs)} skill(s) checked: {report.error_count} error(s), {warns} warning(s)")
    return 1 if report.error_count else 0


if __name__ == "__main__":
    sys.exit(main())
