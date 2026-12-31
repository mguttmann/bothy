### Changed

- CI leaves out the platform jobs on a push to `main` and the test jobs after an edit of a pull
  request's title or body when a finished green run already passed them on the same git tree.
