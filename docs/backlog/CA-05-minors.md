# CA-05 minors (2026-12-29)

Minors from the reviews of the work repository of the cloud service
([28-cloud-agents.md](../spec/28-cloud-agents.md) section 16). The next run in this area takes them
along.

- The size of a fetched result is bounded only by `cloud.git_timeout` and the disk: git has no limit
  for the bytes of a fetch. The checks of 16.5 start after it.
- The history before the base is pushed to the work repository and not scanned for secrets.
- Secrets are found in their known plain forms only: not in UTF-16, not in archives, not when they
  are encoded or split.
- Every session can create the claim of an order it was not given, when it learns the ID. The right
  session then does nothing; no work is lost or mixed.
- A nested repository without a commit in `repo/` makes `save` fail; the session reads why.
- Two paths that differ only in upper and lower case are not refused. A checkout on a file system
  that takes them for one loses a file.
- The rules of 16.1 are checked by the operator, not by the kit.
- A session can create any number of branches below `work/`. Their list is bounded by the output
  limit of a git call, but deleting very many in one push fails, and clean-up then has to be done by
  the operator.
- The scan for secrets reads a file once per kind that may be in it. One pass for all kinds, or
  patterns that start with a fixed text, would be faster for very large files.
- A commit whose objects do not fit together (a file that names a folder) fails in git's fetch, and
  the import reports a failed step to try again, not a refusal. Nothing is imported.
