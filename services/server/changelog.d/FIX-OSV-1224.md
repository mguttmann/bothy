### Fixed

- The image `bothy-postgres` builds again: its pinned pgBackRest 2.59.3 left the PostgreSQL
  project's package repository, so the build also reads the project's signed archive, which keeps
  every version. The version of pgBackRest does not change.
