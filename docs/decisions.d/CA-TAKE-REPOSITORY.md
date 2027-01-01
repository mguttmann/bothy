# CA-TAKE-REPOSITORY Cloud agents: an order for any repository of the host

Rulings on [28-cloud-agents.md](../spec/28-cloud-agents.md) sections 19.1 and 20.3.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-CA-TREP-1 | 2027-01-01 | Owner decision: an order is the authorization for its repository. With `cloud.repository_command` the service takes a new one by itself. | The refusal made agents work on the host or ask for a permission they already had. |
| D-CA-TREP-2 | 2027-01-01 | Finding a clone and searching its history is the work of a program of the operator, with a small contract. | Where the clones lie and what counts as a credential differs per host. |
| D-CA-TREP-3 | 2027-01-01 | A request waits at most 10 seconds for searches, then `repository_checking`. | The Hermes adapter gives up after 30 seconds and the runner after 60; the check of the run and git need their part. |
| D-CA-TREP-4 | 2027-01-01 | What came of a search that no caller waited for is told to the next call, for 10 minutes. | Without it each call would start a new search of a repository that is refused after minutes, and never hear why. |
| D-CA-TREP-5 | 2027-01-01 | Other names are kept with the clone they meant, and a name that belongs to another clone is refused. An asked path is never kept: it is resolved each time and is a known clone or a question for the command. | After a change an old name must not lead to another repository, and a link or the path of a removed worktree can lead elsewhere later. |
| D-CA-TREP-6 | 2027-01-01 | A broken `repositories.json` is logged and counts as empty. | It only costs new searches; a service that does not start stops all work. |
| D-CA-TREP-7 | 2027-01-01 | `repository_checking` and `repository_check_failed` do not count as a reason why a run cannot order (20.7), with `cloud.repository_command` neither does `unknown_repository`. | The hook of 19.4 would let local agents pass for ten minutes, and no work may move to the host in silence. Without the command the owner has to change the configuration first, so it counts as before. |
| D-CA-TREP-8 | 2027-01-01 | Device and inode of the git folder and the time of its `description` stand with each taken clone and each other name; when they differ, the command is asked again. Clones of the configuration have none. | Another clone at the same path was never searched for credentials. |
