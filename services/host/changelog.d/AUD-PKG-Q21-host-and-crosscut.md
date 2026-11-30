### Fixed

- The host service forgets a session an hour after it reported its end or the server closed it,
  instead of remembering every session until the next restart.
- The macOS packages of the host service and of the computer helper install their folders with
  0755 whatever the umask of the build; a build with `umask 077` installed 0700 folders and the
  helper did not start.
