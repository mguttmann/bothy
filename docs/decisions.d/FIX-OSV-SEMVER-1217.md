# FIX-OSV-SEMVER-1217 Advisory gate red on main for semver

`make osv` failed on main in run 50090071931 (push of 518fd6ead, 2026-12-17) for
GHSA-rfgr-cjwv-66j6 (CVE-2026-137201), among other findings that their own pull requests fix.
No change of the repository caused it: the advisory affects semver before 5.7.3, 6.0.0 to before
6.3.2 and 7.0.0 to before 7.8.6 (https://osv.dev/GHSA-rfgr-cjwv-66j6, retrieved 2026-12-17), and
the lock files of the Node development tools, the GitHub app and the TypeScript SDK held 7.8.5.

| No | Date | Ruling | Reason |
|---|---|---|---|
| FOS/1 | 2026-12-17 | `tools/node/package.json` overrides semver to 7.8.6, and the lock files of `tools/node`, `plugins/github-app` and `sdk/typescript` take that release; no other package of these lock files moves and no finding is accepted. `@sonar/scan` stays on its pinned release; the override goes when the scanner moves to a release that asks for a fixed semver itself. | A fixed release exists, so the finding is fixed and not accepted (docs/quality/gates.md, "Advisories"). In the GitHub app and the SDK every dependent asks for a range that 7.8.6 satisfies, so only the lock entry moves. In the Node tools `@sonar/scan` 5.0.1 asks for semver 7.8.5 exactly (https://registry.npmjs.org/@sonar/scan/5.0.1, retrieved 2026-12-17), so the lock entry needs the override, as node-forge did (FMO/2 in `docs/decisions.d/FIX-MAIN-OSV-1111.md`); `@sonar/scan` 5.1.0 asks for 7.8.6 itself, and its update is a tool change of its own. 7.8.6 is a patch release with the same API. `npm install --package-lock-only` with npm 11 leaves all three lock files unchanged. |
| FOS/2 | 2026-12-17 | The lock file of `plugins/grafana-bothy-live` (semver 6.3.1 and 7.8.5) is not part of this change. | Its open dependency update (Dependabot, pull request 1894) moves it to 6.3.2 and 7.8.6; a second edit of the same lock file would only conflict with it. |
