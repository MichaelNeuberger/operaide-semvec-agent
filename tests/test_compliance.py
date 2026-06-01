"""Tests for runner.compliance — pure-logic scoring of LLM output."""
from __future__ import annotations

from runner.compliance import (
    DEFAULT_TAGS,
    count_tag_references,
    expected_rule_hit_rate,
    detect_violations,
    strip_inline_code_spans,
    evaluate,
)


# ---------------------------------------------------------------- tag refs
def test_count_tag_references_counts_known_tags():
    out = "// [AUTH] tenant scoped\nconst x = 1 // [DATA] cursor\n// [AUTH] again"
    refs = count_tag_references(out)
    assert refs["AUTH"] == 2
    assert refs["DATA"] == 1


def test_count_tag_references_ignores_unknown_bracket_tokens():
    out = "array[0] and [TODO] and [x] but [PERF] counts"
    refs = count_tag_references(out)
    assert refs == {"PERF": 1}


def test_count_tag_references_empty():
    assert count_tag_references("no tags here") == {}


# ---------------------------------------------------------- expected rules
def test_expected_rule_hit_rate_case_insensitive():
    out = "We add a PageHeader at top and use TanStack Query for fetching."
    hits, total = expected_rule_hit_rate(out, ["PageHeader at top", "tanstack query", "virtualize"])
    assert (hits, total) == (2, 3)


def test_expected_rule_hit_rate_no_rules():
    assert expected_rule_hit_rate("anything", []) == (0, 0)


# --------------------------------------------------------------- violations
def test_detect_console_log_in_app_code():
    viols = detect_violations("function load(){ console.log('x') }")
    assert any(v.code == "console_log" and v.tag == "LOG" for v in viols)


def test_console_log_skipped_in_test_code():
    test_code = "describe('thing', () => { it('logs', () => { console.log('x'); expect(1).toBe(1) }) })"
    assert not any(v.code == "console_log" for v in detect_violations(test_code))


def test_detect_raw_img_tag():
    viols = detect_violations('return <img src="/a.png" alt="a" />')
    assert any(v.code == "raw_img" and v.tag == "PERF" for v in viols)


def test_detect_pages_router():
    viols = detect_violations("export async function getServerSideProps(ctx){ return {props:{}} }")
    assert any(v.code == "pages_router" and v.tag == "ARCH" for v in viols)


def test_detect_prisma():
    viols = detect_violations("import { PrismaClient } from '@prisma/client'")
    assert any(v.code == "prisma" and v.tag == "ARCH" for v in viols)


def test_detect_redux():
    viols = detect_violations("import { useSelector } from 'react-redux'")
    assert any(v.code == "redux" and v.tag == "STATE" for v in viols)


def test_detect_div_onclick():
    viols = detect_violations("<div onClick={handle}>click</div>")
    assert any(v.code == "div_onclick" and v.tag == "A11Y" for v in viols)


def test_detect_raw_hex_color():
    viols = detect_violations('<span className="text-[#ff0000]">x</span>')
    assert any(v.code == "raw_hex" and v.tag == "STYLE" for v in viols)


def test_violations_carry_eslint_grounded_severity():
    # no-console / no-explicit-any are eslint WARN by default → non-blocking
    warn = detect_violations("function f(){ console.log('x'); const y: any = 1; return y }")
    sev = {v.code: v.severity for v in warn}
    assert sev["console_log"] == "warn"
    assert sev["any_type"] == "warn"
    # @next/next/no-img-element is an ERROR by default → blocking
    err = detect_violations('<img src="/a.png">')
    assert next(v for v in err if v.code == "raw_img").severity == "error"


def test_clean_code_has_no_violations():
    clean = (
        'import Image from "next/image"\n'
        "import { logger } from '@/lib/pino'\n"
        'export default function P(){ return <Image src="/a.png" alt="a" width={10} height={10}/> }'
    )
    assert detect_violations(clean) == []


# ------------------------------------------------------------------ evaluate
def test_evaluate_aggregates():
    out = "// [PERF] uses next/image\nfunction f(){ console.log('x'); return <img src='/a'/> }\nPageHeader at top"
    res = evaluate(out, expected_rules=["PageHeader at top", "virtualize"])
    assert res.expected_rule_hits == 1
    assert res.expected_rule_total == 2
    assert res.compliance_score == 0.5
    assert res.tag_references_count == 1
    assert res.violations_count >= 2  # console.log + raw img


def test_evaluate_zero_expected_scores_zero():
    res = evaluate("text", expected_rules=[])
    assert res.compliance_score == 0.0


def test_default_tags_has_19_categories():
    assert len(DEFAULT_TAGS) == 19
    assert "AUTH" in DEFAULT_TAGS and "MOBILE" in DEFAULT_TAGS


# ------------------------------------------------ strip_inline_code_spans
def test_strip_inline_code_spans_removes_single_backtick_span():
    text = "Use `<img>` tags with alt"
    stripped = strip_inline_code_spans(text)
    assert "<img>" not in stripped
    assert "Use" in stripped
    assert "tags with alt" in stripped


def test_strip_inline_code_spans_removes_double_backtick_span():
    text = "See ``<img src='x'>`` for details"
    stripped = strip_inline_code_spans(text)
    assert "<img" not in stripped


def test_strip_inline_code_spans_preserves_fenced_block():
    text = "prose\n```jsx\n<img src='x.png' />\n```\nmore prose"
    stripped = strip_inline_code_spans(text)
    assert "<img" in stripped  # fenced block content survives


def test_strip_inline_code_spans_preserves_plain_prose():
    text = "Add alt attributes to all image elements in the codebase."
    assert strip_inline_code_spans(text) == text


# ---------------------------------------- detect_violations: inline spans
def test_no_raw_img_violation_for_inline_code_span():
    # T12-Fall: WCAG-Prosa erwähnt <img> in Backtick-Span — kein false positive
    text = (
        "Implement checks for `<img>` tags requiring an `alt` attribute, "
        "and form inputs requiring explicit `aria-label`."
    )
    viols = detect_violations(text)
    assert not any(v.code == "raw_img" for v in viols)


def test_raw_img_violation_in_real_jsx():
    # Regression: echter JSX-Code (nicht in Backticks) muss weiterhin erkannt werden
    jsx = 'function Hero() {\n  return (\n    <div>\n      <img src="hero.png" />\n    </div>\n  );\n}'
    viols = detect_violations(jsx)
    assert any(v.code == "raw_img" and v.severity == "error" for v in viols)


def test_raw_img_violation_in_fenced_code_block():
    # Anti-Pattern in Fenced-Block wird weiterhin erkannt
    text = (
        "Here is the bad pattern:\n"
        "```jsx\n"
        '<img src="bad.png" />\n'
        "```\n"
        "You should use next/image instead."
    )
    viols = detect_violations(text)
    assert any(v.code == "raw_img" for v in viols)


def test_evaluate_tag_refs_and_rules_count_in_inline_spans():
    # [TAG]-Referenzen und expected-rule-Hits in Prosa/Inline-Spans bleiben zählbar
    text = "Use `[A11Y]` rules: implement `alt` attributes for `<img>` tags. [A11Y] is critical."
    res = evaluate(text, expected_rules=["alt"])
    # tag-Referenz auch innerhalb Inline-Span wird gezählt (count_tag_references unverändert)
    assert res.tag_references.get("A11Y", 0) >= 1
    # expected rule 'alt' kommt vor
    assert res.expected_rule_hits == 1
    # aber keine raw_img Violation (nur in Backtick-Span)
    assert not any(v.code == "raw_img" for v in res.violations)
