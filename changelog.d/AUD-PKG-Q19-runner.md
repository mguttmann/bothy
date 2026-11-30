### Fixed

- After "Try again" for a failed clone or initialization, the new project dialog no longer
  repeats the old error at once; it says that the runner retries after its retry interval and
  keeps checking until `ui.new_project_wait`, which can end before the runner's next attempt.
