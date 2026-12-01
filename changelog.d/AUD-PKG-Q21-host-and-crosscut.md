### Changed

- `make docs` fails on a reference into the specification that points nowhere: a missing
  `docs/spec` file, a quoted label the chapter does not contain, or an old German name; the
  existing references were corrected.
- `make lint` fails on a Python `# noqa` or a Dart `// ignore` without its rule and a reason, as
  Go already did; every existing suppression now says why.
- gosec no longer checks the tests of the server and the host service, so their inline
  exemptions are gone and only those of product code remain.
- CONTRIBUTING.md explains the reference notation of comments and API texts (`13 4.6`,
  `R-API-27`, ticket IDs), and the API and SDK references link to it.
