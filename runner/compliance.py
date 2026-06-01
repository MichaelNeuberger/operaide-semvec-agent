"""Compliance scoring for LLM output against the Operaide spec.

Three signals per task output:
1. tag_references  — how many `[TAG]` rule references the model emitted (memory-awareness)
2. expected_rule   — hit-rate of task-specific expected rule substrings
3. violations      — hard anti-patterns that contradict known spec rules
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

# Canonical Operaide spec categories (tag prefixes). Load-bearing for routing.
DEFAULT_TAGS: frozenset[str] = frozenset({
    "ARCH", "STACK", "STATE", "STYLE", "COMP", "PAGE", "DATA", "AUTH", "ERR",
    "TEST", "LOG", "BUILD", "NAME", "A11Y", "I18N", "PERF", "API", "DB", "MOBILE",
})

_TAG_RE = re.compile(r"\[([A-Z][A-Z0-9]{1,5})\]")  # category tags start with a letter
_TEST_MARKERS = ("describe(", "it(", "test(", "expect(", ".test.", ".spec.", "vitest")


@dataclass(frozen=True)
class Violation:
    code: str
    tag: str
    message: str
    severity: str = "error"  # "error" = merge-blocking (CI fails), "warn" = lint warning


@dataclass
class ComplianceResult:
    expected_rule_hits: int
    expected_rule_total: int
    compliance_score: float
    tag_references_count: int
    tag_references: dict[str, int]
    violations: list[Violation] = field(default_factory=list)

    @property
    def violations_count(self) -> int:
        return len(self.violations)


def count_tag_references(text: str, known_tags: frozenset[str] = DEFAULT_TAGS) -> dict[str, int]:
    """Count `[TAG]` references, restricted to known spec categories."""
    counts = Counter(t for t in _TAG_RE.findall(text) if t in known_tags)
    return dict(counts)


def expected_rule_hit_rate(text: str, expected_rules: list[str]) -> tuple[int, int]:
    """Case-insensitive substring hit-rate for task-specific expected rules."""
    if not expected_rules:
        return 0, 0
    low = text.lower()
    hits = sum(1 for rule in expected_rules if rule.lower() in low)
    return hits, len(expected_rules)


# Matches inline code spans (single or double backtick) that are NOT part of a
# triple-backtick fenced block.  Used to suppress false-positive violations from
# documentation text that merely *mentions* an anti-pattern.
_FENCED_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"``[^`].*?``|`[^`\n]+`")


def strip_inline_code_spans(text: str) -> str:
    """Replace single/double-backtick inline code spans with spaces.

    Triple-backtick fenced blocks are left intact so their content continues to
    be scanned for anti-patterns.  Plain prose is returned unchanged.
    """
    # Protect fenced blocks by replacing them with placeholders, strip inline
    # spans from the rest, then restore the placeholders.
    fenced: list[str] = []

    def _stash_fence(m: re.Match) -> str:
        fenced.append(m.group(0))
        return f"\x00FENCE{len(fenced) - 1}\x00"

    text_protected = _FENCED_BLOCK_RE.sub(_stash_fence, text)
    text_stripped = _INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), text_protected)

    for i, block in enumerate(fenced):
        text_stripped = text_stripped.replace(f"\x00FENCE{i}\x00", block)

    return text_stripped


# Anti-pattern checks: (code, tag, compiled regex, message).
# Each maps to a concrete, review-testable spec rule.
_VIOLATION_CHECKS: list[tuple[str, str, re.Pattern[str], str]] = [
    ("raw_img", "PERF", re.compile(r"<img[\s>]"),
     "Raw <img> tag — must use next/image (PERF)."),
    ("pages_router", "ARCH", re.compile(r"\b(getServerSideProps|getStaticProps)\b"),
     "Pages Router data fn — App Router only (ARCH)."),
    ("prisma", "ARCH", re.compile(r"PrismaClient|@prisma/client"),
     "Prisma usage — Drizzle ORM is mandatory (ARCH)."),
    ("redux", "STATE", re.compile(r"react-redux|createStore\("),
     "Redux usage — Zustand is mandatory (STATE)."),
    ("div_onclick", "A11Y", re.compile(r"<div[^>]*\sonClick"),
     "Clickable <div> — use <button>/<a> for keyboard access (A11Y)."),
    ("raw_hex", "STYLE", re.compile(r"#[0-9a-fA-F]{3,6}\b"),
     "Raw hex color — use semantic design tokens (STYLE)."),
    ("dangerous_html", "STACK", re.compile(r"dangerouslySetInnerHTML"),
     "dangerouslySetInnerHTML — sanitize/avoid raw HTML injection."),
    ("any_type", "NAME", re.compile(r":\s*any\b"),
     "TypeScript `any` — use precise types (NAME)."),
]


# Lint warnings that do NOT block a merge, mirroring eslint defaults:
# no-console = warn, @typescript-eslint/no-explicit-any = warn, style nits = warn.
# Everything else (Pages Router, Prisma, raw <img> via @next/next/no-img-element,
# clickable div, dangerouslySetInnerHTML, …) is an error that fails CI.
_WARN_CODES: frozenset[str] = frozenset({"console_log", "any_type", "raw_hex"})


def _severity(code: str) -> str:
    return "warn" if code in _WARN_CODES else "error"


def detect_violations(text: str) -> list[Violation]:
    """Detect anti-patterns with eslint-grounded severity. console.log is skipped
    for test-file output.  Inline-code spans (single/double backtick) are ignored
    so that documentation prose mentioning an anti-pattern does not produce a
    false-positive violation."""
    viols: list[Violation] = []
    cleaned = strip_inline_code_spans(text)

    is_test_code = any(m in text for m in _TEST_MARKERS)
    if not is_test_code and re.search(r"console\.log\s*\(", cleaned):
        viols.append(Violation("console_log", "LOG",
                                "console.log in app code — use pino structured logging (LOG).",
                                _severity("console_log")))

    for code, tag, pattern, msg in _VIOLATION_CHECKS:
        if pattern.search(cleaned):
            viols.append(Violation(code, tag, msg, _severity(code)))
    return viols


def blocking_violations(violations) -> list:
    """Filter to merge-blocking (error-severity) violations. Accepts Violation
    objects or serialized dicts (from result JSON)."""
    def sev(v):
        return v.severity if isinstance(v, Violation) else v.get("severity", "error")
    return [v for v in violations if sev(v) == "error"]


def evaluate(text: str, expected_rules: list[str],
             known_tags: frozenset[str] = DEFAULT_TAGS) -> ComplianceResult:
    """Aggregate all compliance signals for one LLM output."""
    hits, total = expected_rule_hit_rate(text, expected_rules)
    refs = count_tag_references(text, known_tags)
    return ComplianceResult(
        expected_rule_hits=hits,
        expected_rule_total=total,
        compliance_score=(hits / total) if total else 0.0,
        tag_references_count=sum(refs.values()),
        tag_references=refs,
        violations=detect_violations(text),
    )
