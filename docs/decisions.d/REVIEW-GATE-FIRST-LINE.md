# REVIEW-GATE-FIRST-LINE The pre-push review gate reads the verdict as the red team writes it

Owner instruction of 2026-12-02: the pre-push gate must accept the red-team report as the red
team writes it, because agents store the report unchanged and never write a verdict line
themselves.

| No | Date | Ruling | Reason |
|---|---|---|---|
| REVIEW-GATE-FIRST-LINE/1 | 2026-12-02 | `tools/hooks/review_gate.py` accepts `.review/<sha>.md` when its first non-empty line is exactly `Urteil: JA`; a report with `Urteil: JA` as its last non-empty line (the form before this ruling) still passes. Every other line that states a verdict (`Urteil:` in any case, anywhere in the line) must be the same exact `Urteil: JA`, otherwise the report contradicts itself and the gate refuses it. Refused as before: a missing or empty report, `Urteil: NEIN ...`, lower case, a bare `JA`. This replaces "last line `Urteil: JA`" of D-W-32 and R-QA-13. | The red team (docs/quality/red-team-gate.md) puts its verdict on the first line and its findings after it, so the old rule refused every unchanged red-team report and pushed agents to append a verdict line of their own, which defeats the gate. Old reports keep working so that a commit reviewed before the change needs no second review. A report that names `Urteil: NEIN` anywhere, for example in an addendum after a yes, is not a clear yes; refusing it costs at most one more review round. |
