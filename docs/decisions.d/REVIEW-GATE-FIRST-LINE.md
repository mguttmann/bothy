# REVIEW-GATE-FIRST-LINE The pre-push review gate reads the verdict as the red team writes it

Owner instruction of 2026-12-02: the pre-push gate must accept the red-team report as the red
team writes it, because agents store the report unchanged and never write a verdict line
themselves.

| No | Date | Ruling | Reason |
|---|---|---|---|
| REVIEW-GATE-FIRST-LINE/1 | 2026-12-02 | `tools/hooks/review_gate.py` accepts `.review/<sha>.md` when its first non-empty line is exactly `Urteil: JA`; a report with `Urteil: JA` as its last non-empty line (the form before this ruling) still passes. A report that contradicts that verdict is refused: a line that starts with `Urteil` (after Markdown markers such as `#` or `**`, in any case) and is not the exact `Urteil: JA`, or a line that names `Urteil` and later the word `NEIN`, for example an addendum `Addendum: Urteil: NEIN`. Inline code spans do not count, so a finding may quote the tokens. Refused as before: a missing or empty report, `Urteil: NEIN ...`, lower case, a bare `JA`. This replaces "last line `Urteil: JA`" of D-W-32 and R-QA-13. | The red team (docs/quality/red-team-gate.md) puts its verdict on the first line and its findings after it, so the old rule refused every unchanged red-team report and pushed agents to append a verdict line of their own, which defeats the gate. Old reports keep working so that a commit reviewed before the change needs no second review. A report that states NEIN anywhere outside a quotation is not a clear yes; refusing it costs at most one more review round. A review of the gate or its documents quotes the tokens, which is why code spans are left out. Not covered: a second verdict in other words (for example English `Verdict: NO`); the reviewer's brief asks for the German token. |
