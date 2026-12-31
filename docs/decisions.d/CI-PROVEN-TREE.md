# CI-PROVEN-TREE Leave out jobs that an earlier run passed on the same tree

Owner request: pull requests wait for hours for the five macOS machines GitHub gives at once, and a
push to `main` and an edit of title or body run jobs again that tested the same tree before.

| No | Date | Ruling | Reason |
|---|---|---|---|
| CI-PROVEN-TREE/1 | 2026-12-31 | A push to `main` leaves out the platform jobs (macOS, iOS, Windows, Android) and an edit of title or body every conditional job and `sonar`, each only when `tools/ci/ci_proof.py` finds a finished green pull request run that passed the job on the same git tree. Any doubt or error keeps the full plan. Supersedes for these cases LG/3 (an edit runs the whole workflow) and D-CSMQ-1 (a push to `main` keeps the full run). | The tree holds the workflow and the tools too, so the same job on it tests nothing new. The Linux jobs of `main` stay: they are not scarce, and the analysis of `main` reads their coverage. |
| CI-PROVEN-TREE/2 | 2026-12-31 | The job `plan` is named `plan (${{ github.sha }})`, and the proof reads the tested merge commit from that name. | The Actions API names only the head commit of a pull request run. GitHub evaluates the name; a test, an artifact, a cache or a check run cannot change it. `referenced_workflows` was not used: a workflow can name any commit there. An OIDC token would need `id-token: write`. |
| CI-PROVEN-TREE/3 | 2026-12-31 | No proof for a branch when any pull request of it ever had another base than `main`, for a fork, for a run of another event, workflow file, head commit or branch, and for a job older than 7 days. | A run executes the workflow of the merge of base and head. With a base of their own, an author could run another `ci.yml` for the same head commit and write any commit into the name. With `main` as the only base, a changed workflow comes from the head commit and is part of the compared tree. Runner images and downloads are not part of the tree, so a pass ages. |
| CI-PROVEN-TREE/4 | 2026-12-31 | An edit keeps cancelling the run in progress. The cancelled run proves nothing: the edit leaves out a job only when another finished green run passed it on the same tree and no later execution of the job on that head failed, was cancelled after its start or still runs. | With a queue behind the running run, `ci-ok` would turn green for the old text before the new text is checked, and a title fixed during a run would wait for a run that is red already. The cost is a full run again when someone edits during the first full run. |
| CI-PROVEN-TREE/5 | 2026-12-31 | `ci-ok` checks against the plan before the proof (`planned`) and accepts a skipped planned job only with the page of the run that proves it (`CI_PROVEN`). The step `proof` runs only in the first attempt of a run. | A skip stays visible and a wrong output fails closed. "Re-run all jobs" is the way to a full run, and a red job cannot disappear behind an older green one. |
| CI-PROVEN-TREE/6 | 2026-12-31 | The job `plan` gets `actions: read` and `pull-requests: read`; `release.yml` and `build-verify.yml` grant them to the call. | The proof reads runs, jobs, pull requests and their events. A called workflow may not ask for more than its caller grants. |

## Open minors

- A change whose plan had no platform job (docs, server) still runs all of them on `main`, because
  no run tested them on that tree.
- A cache written by a pull request run is not visible to other pull requests. When `main` leaves
  out the platform jobs, their caches (Flutter, Swift packages, Gradle) are written on `main` only
  by its next run with these jobs.
