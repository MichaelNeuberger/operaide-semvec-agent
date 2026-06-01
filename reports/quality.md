# Code-quality (LLM-as-judge, 1–5)

A stronger model scored each generated output on a rubric. It rates *apparent* quality of the code fragment (no execution), as an independent cross-check of the substring compliance metric.

| Dimension | agentloop (n=50) |
|---|---|
| correctness | 3.94 |
| structure | 3.4 |
| rule_adherence | 3 |
| completeness | 2.94 |
| overall | 3.32 |