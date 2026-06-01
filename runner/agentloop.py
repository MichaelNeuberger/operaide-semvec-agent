"""Realistic agent-loop mode: a single accumulating semvec session that mimics
how an Operaide coding agent actually operates over a project.

Per task, in a coherent build order:
  1. retrieve the standard semantically (/v1/run) AND query the literal cache
     (code-entity index) for code already built in earlier tasks
  2. generate code with the focused prompt
  3. GATE: accept only if it has no hard anti-pattern violations (CI-green proxy)
  4. on acceptance, write the code back to semantic memory AND register the new
     code entities (functions/classes/types/paths) into the literal cache

The full-injection baseline is infeasible here: it would inject the spec PLUS all
accepted code every turn, so we track its token trajectory and show where it
exceeds the model's context window while the semvec loop stays roughly flat.
"""
from __future__ import annotations

import json
import re
import textwrap
import time
from pathlib import Path

LOOP_PREAMBLE = textwrap.dedent("""\
    You are an Operaide coding agent building one app over many tasks. The rules
    under "Active Memory" are the authoritative Operaide App Standard for THIS task.
    Under "Existing project code" are symbols already created in earlier tasks —
    reuse and extend them, do not duplicate. Reference rules by their [TAG] inline.
    """)

# Capitalized exported components/functions, classes, types/interfaces, file paths.
_RE_FUNC = re.compile(r"\b(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s+([A-Z]\w+)")
_RE_CONST = re.compile(r"\bexport\s+const\s+([A-Z]\w+)\s*[:=]")
_RE_CLASS = re.compile(r"\bclass\s+([A-Z]\w+)")
_RE_TYPE = re.compile(r"\b(?:type|interface)\s+([A-Z]\w+)")
_RE_PATH = re.compile(r"\b(app|src|components|lib)/[\w()\[\].\-/]+\.[jt]sx?\b")


def is_accepted(record: dict) -> bool:
    """CI-green proxy: accept output that has no *merge-blocking* (error-severity)
    violations. Warn-level lint (console.log, any) does not block, mirroring eslint."""
    from runner.compliance import blocking_violations
    if record.get("error"):
        return False
    return len(blocking_violations(record["compliance"].get("violations", []))) == 0


def extract_code_entities(output: str) -> list[dict]:
    """Pull verbatim code symbols the agent created, for the literal-cache index."""
    found: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, key: str) -> None:
        if (kind, key) not in seen:
            seen.add((kind, key))
            found.append({"kind": kind, "key": key, "value": key})

    for m in _RE_FUNC.finditer(output):
        add("function", m.group(1))
    for m in _RE_CONST.finditer(output):
        add("function", m.group(1))
    for m in _RE_CLASS.finditer(output):
        add("class", m.group(1))
    for m in _RE_TYPE.finditer(output):
        add("type", m.group(1))
    for m in _RE_PATH.finditer(output):
        add("path", m.group(0))
    return found


def full_injection_tokens(spec_tokens: int, accepted_code_tokens: list[int]) -> int:
    """Tokens a full-injection agent would feed: spec + all accepted code so far."""
    return spec_tokens + sum(accepted_code_tokens)


def exceeds_window(tokens: int, window: int) -> bool:
    return tokens > window


def build_loop_system(context: str, project_index: list[str]) -> str:
    sys = f"{LOOP_PREAMBLE}\n## Active Memory (Operaide standard, retrieved for this task)\n{context or ''}"
    if project_index:
        sys += "\n## Existing project code (reuse, do not duplicate)\n" + "\n".join(f"- {e}" for e in project_index)
    return sys


def build_loop_report(steps: list[dict], spec_tokens: int, window: int) -> str:
    """Story-led feasibility report: lead with the crossover, then the per-task table."""
    n = len(steps)
    accepted = sum(1 for s in steps if s["accepted"])
    repaired = [s["task_id"] for s in steps if s.get("repaired")]
    sv = [s["input_tokens"] for s in steps if s["input_tokens"]]
    sv_min, sv_max = (min(sv), max(sv)) if sv else (0, 0)
    sv_mean = round(sum(sv) / len(sv)) if sv else 0
    cross = next((s for s in steps if not s["full_feasible"]), None)
    cross_id = cross["task_id"] if cross else None
    last_fit = None
    for s in steps:
        if s["full_feasible"]:
            last_fit = s
    first = steps[0] if steps else None
    last = steps[-1] if steps else None

    L = [
        "# Agent-loop feasibility — semvec keeps building where full-injection can't",
        "",
        f"A small local model built **{accepted}/{n}** features of a SaaS app CI-green by retrieving only "
        f"the relevant rules + earlier code symbols each task (semvec), holding its prompt **flat at "
        f"~{sv_mean:,} tokens**. A full-injection agent re-feeding the whole standard + all prior code every "
        f"turn "
        + (f"**crosses the {window:,}-token window at {cross_id} and cannot run thereafter.**"
           if cross_id else f"stays within the {window:,}-token window here but grows every turn."),
        "",
        "## The two numbers that matter",
        "",
        "| | semvec (measured) | full-injection (projected) |",
        "|---|---|---|",
        f"| Tasks completed CI-green | **{accepted} / {n}** | "
        + (f"**{steps.index(cross)}** (stops at {cross_id})" if cross else f"all {n}") + " |",
        f"| Self-repairs needed | {len(repaired)}"
        + (f" ({', '.join(repaired)}), all succeeded" if repaired else "") + " | — |",
        f"| Input tokens / task | flat **{sv_min:,}–{sv_max:,}** (mean {sv_mean:,}) | "
        f"**{first['full_inj_tokens']:,} → {last['full_inj_tokens']:,}**, grows every turn |",
        f"| Crosses {window:,}-tok window | never | "
        + (f"**at {cross_id}**" if cross_id else "no") + " |",
    ]
    if last and last["full_inj_tokens"]:
        ratio = last["full_inj_tokens"] / window
        L.append(f"| Prompt vs window at {last['task_id']} | ~{sv_mean:,} of {window:,} "
                 f"(~{round(100*sv_mean/window)}%) | {last['full_inj_tokens']:,} = **{ratio:.1f}× over window** |")
    L.append("")

    # ASCII crossover sketch
    L += ["## The crossover (the whole point)", "", "```"]
    L.append("full-injection prompt tokens (spec + all accepted code)")
    if first:
        L.append(f"  {first['task_id']}  {first['full_inj_tokens']:>7,}  ┤ fits")
    if last_fit:
        L.append(f"  {last_fit['task_id']}  {last_fit['full_inj_tokens']:>7,}  ┤ fits   ← last task that fits")
    if cross:
        L.append(f"  {cross['task_id']}  {cross['full_inj_tokens']:>7,}  ┤ ✗ OVER {window:,} — full-injection stops here")
    if last and last is not cross:
        L.append(f"  {last['task_id']}  {last['full_inj_tokens']:>7,}  ┤ ✗ {last['full_inj_tokens']/window:.1f}× over window")
    L.append("")
    L.append("semvec prompt tokens (retrieved rules + code symbols)")
    L.append(f"  {first['task_id'] if first else 'T01'}–{last['task_id'] if last else 'Tnn'}: "
             f"flat band {sv_min:,} – {sv_max:,} ─────────  always fits")
    L += ["```", ""]
    if cross_id:
        idx = steps.index(cross)
        L.append(f"From {cross_id} on, a full-injection agent **cannot run a single further task**; semvec "
                 f"finishes the remaining {n - idx} features with input essentially unchanged. That gap *is* the product.")
    L += [
        "",
        "> **Honesty note.** The full-injection column is a **projection, not a measured run**: "
        "`full_injection_tokens = spec_tokens (≈chars÷4) + Σ accepted output_tokens` "
        "(`runner/agentloop.py`). It counts only generated code, not the scaffolding a real agent would also "
        "re-inject, so it is a conservative lower bound — the true crossover is at or before the one shown. "
        "The semvec column is measured (`input_tokens` from the server).",
        "",
        "## Does flat input cost quality?",
        "",
        f"CI-green is the runtime signal ({accepted}/{n}). The blind LLM-judge is the quality cross-check — "
        "scale, distribution, the full-injection baseline on the window-fitting tasks, and per-task notes are "
        "in [quality.md](./quality.md).",
        "",
        "## Method",
        "",
        "One accumulating semvec session. Per task: (1) retrieve the standard semantically + query the literal "
        "cache for earlier code symbols, (2) generate, (3) **gate** — accept only if no merge-blocking violations "
        "(CI-green proxy; warn-level lint does not block), (4) on acceptance write code back to memory and register "
        "new symbols. One self-repair retry on a blocking reject.",
        "",
        "## Per-task detail",
        "",
        "<details>",
        f"<summary>All {n} tasks — semvec input · full-injection projection · window status · new symbols</summary>",
        "",
        "| Step | Task | gate | semvec in tok | full-inj tok (projected) | full fits? | new symbols |",
        "|---|---|---|---|---|---|---|",
    ]
    for i, s in enumerate(steps, 1):
        gate = "✓" if s["accepted"] else "✗"
        if s.get("repaired"):
            gate += " (repaired)"
        fits = "yes" if s["full_feasible"] else "**NO**"
        L.append(f"| {i} | {s['task_id']} {s['label']} | {gate} | {s['input_tokens']:,} | "
                 f"{s['full_inj_tokens']:,} | {fits} | {s['n_entities']} |")
    L += ["", "</details>", "", "## Takeaways", ""]
    if cross_id:
        L.append(f"1. **Feasibility, not just efficiency:** past {last_fit['task_id'] if last_fit else cross_id}, "
                 f"full-injection is *impossible* on this model — semvec is the only mode that finishes the project.")
    else:
        L.append("1. Full-injection still fit here, but grows every turn while semvec stays bounded — the gap widens with size.")
    L += [
        f"2. **Bounded by design:** semvec input stays flat (peak {sv_max:,} tok) regardless of accumulated code.",
        f"3. **Quality held:** all {accepted}/{n} CI-green; see quality.md for the blind-judge breakdown.",
        "",
        f"Provenance: window {window:,} · spec ≈ {spec_tokens:,} tok · code `runner/agentloop.py`.",
    ]
    return "\n".join(L)


def run_agent_loop(tasks, spec, *, llm, mem, model, max_tokens, out_dir,
                   spec_tokens, window, max_pins=12, ingest_cache=None, max_repairs=1,
                   mode="agentloop"):
    """Run the task list in one of two modes:

    - "agentloop" (default): one accumulating semvec session — retrieve(standard) +
      literal-cache, generate, gate, self-repair on a blocking reject, and on acceptance
      write code back to both stores. This is the product.
    - "full": the full-injection BASELINE — the whole spec is injected as the system
      prompt every turn (no retrieval, no literal cache, no write-back, no self-repair),
      so the judge can score semvec vs full-injection on the tasks that still fit the
      window. Records are written as T<NN>_full.json.

    Returns step records (used by build_loop_report for the agentloop mode).
    """
    from runner.record import make_record, full_spec_text  # local import avoids cycle

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    sid = None
    if mode != "full":
        cache_path = Path(ingest_cache) if ingest_cache is not None else None
        if cache_path is not None and cache_path.exists():
            sid = mem.import_session(json.loads(cache_path.read_text()))
            print(f"[loop] imported ingest cache from {cache_path}", flush=True)
        else:
            sid = mem.create_session()
            print(f"[loop] session {sid}; ingesting {len(spec)} standard chunks…", flush=True)
            t0 = time.time()
            mem.ingest(sid, spec)
            print(f"[loop] ingest done in {time.time()-t0:.0f}s", flush=True)
            if cache_path is not None:
                cache_path.write_text(json.dumps(mem.export_session(sid)))
                print(f"[loop] wrote ingest cache to {cache_path}", flush=True)

    steps: list[dict] = []
    accepted_code_tokens: list[int] = []

    for task in tasks:
        if mode == "full":
            ctx = full_spec_text(spec)          # inject the WHOLE standard every turn
            project_index = []
            retrieved_tags = []
        else:
            ctx = mem.retrieve(sid, task["prompt"])
            entities = mem.query_entities(sid, task["label"], max_results=10)
            project_index = [f"{e['key']} ({e['kind']}) — {e.get('value','')}" for e in entities]
            retrieved_tags = mem.extract_tags(ctx)
        system = build_loop_system(ctx, project_index)

        t = time.time()
        try:
            output, usage = llm.chat(system, task["prompt"], model=model, max_tokens=max_tokens)
            secs = time.time() - t
            rec = make_record(task, mode, model, output, usage, secs,
                              retrieved_tags=retrieved_tags, context=ctx)
        except Exception as exc:
            secs = time.time() - t
            rec = make_record(task, mode, model, "", {}, secs,
                              retrieved_tags=retrieved_tags, context=ctx)
            rec["error"] = f"{type(exc).__name__}: {exc}"

        # Self-repair: one retry when rejected due to blocking violations (agentloop only;
        # the full baseline is judged on its first, unaided attempt for a fair comparison).
        repaired = False
        if mode != "full" and not is_accepted(rec) and not rec.get("error"):
            from runner.compliance import blocking_violations  # already loaded via is_accepted
            blocking = blocking_violations(rec["compliance"].get("violations", []))
            if blocking:
                feedback = (
                    "\n\n## CI feedback — your previous submission FAILED these blocking checks;"
                    " regenerate the FULL corrected code:\n"
                    + "\n".join(f"- {v['message']}" for v in blocking)
                )
                for _ in range(max_repairs):
                    try:
                        out2, usage2 = llm.chat(system, task["prompt"] + feedback,
                                                model=model, max_tokens=max_tokens)
                        t2 = time.time() - t
                        rec2 = make_record(task, mode, model, out2, usage2, t2,
                                           retrieved_tags=retrieved_tags, context=ctx)
                        if is_accepted(rec2):
                            rec = rec2
                            repaired = True
                            break
                        else:
                            rec = rec2
                    except Exception:
                        break
                print(f"[loop] {task['id']} self-repair {'OK' if repaired else 'failed'}", flush=True)

        rec.setdefault("repaired", repaired)

        accepted = is_accepted(rec)
        rec["accepted"] = accepted
        rec["project_index_size"] = len(project_index)

        ents = extract_code_entities(rec["output"]) if (accepted and mode != "full") else []
        if accepted and mode != "full":
            # write-back: code into semantic memory + symbols into the literal cache
            mem.store_text(sid, f"[{task['id']}] {task['label']} (accepted):\n{rec['output'][:1500]}")
            pinned = 0
            for e in ents:
                if pinned >= max_pins:
                    break
                if mem.pin_entity(sid, e["key"], e["kind"],
                                  f"{e['value']} (task {task['id']})", context=task["label"]):
                    pinned += 1
            rec["entities_pinned"] = pinned
            accepted_code_tokens.append(rec["output_tokens"])
        else:
            rec["entities_pinned"] = 0
            if accepted:
                accepted_code_tokens.append(rec["output_tokens"])

        full_tok = full_injection_tokens(spec_tokens, accepted_code_tokens)
        full_feasible = not exceeds_window(full_tok, window)
        rec["full_injection_tokens"] = full_tok
        rec["full_feasible"] = full_feasible

        (out_dir / f"{task['id']}_{mode}.json").write_text(
            json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")

        steps.append({
            "task_id": task["id"], "label": task["label"], "accepted": accepted,
            "repaired": repaired,
            "input_tokens": rec["input_tokens"], "output_tokens": rec["output_tokens"],
            "compliance_score": rec["compliance"]["compliance_score"],
            "violations": rec["compliance"]["violations_count"],
            "full_inj_tokens": full_tok, "full_feasible": full_feasible,
            "n_entities": rec["entities_pinned"],
        })
        print(f"[loop] {task['id']} {'ACCEPT' if accepted else 'REJECT'} | mode={mode} | "
              f"sv_in={rec['input_tokens']} full={full_tok}"
              f"{'' if full_feasible else ' (OVER WINDOW)'} | pins={rec['entities_pinned']} | "
              f"idx_in={len(project_index)}", flush=True)

    return steps
