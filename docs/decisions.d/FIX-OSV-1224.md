# FIX-OSV-1224 Advisory gate red on main after new advisories

The full scan of `make osv` fails on main (f7db9355f) with six findings in three lock files. No
change of the repository caused them: the advisories were published or completed since the last
green scan. Every affected package is a build, test or gate tool; none ships.

| No | Date | Ruling | Reason |
|---|---|---|---|
| OSV-1224/1 | 2026-12-24 | `tools/node/package.json` overrides axios to 1.22.0, and the lock file takes es-toolkit 1.54.0 inside the `^1.45.1` range of mermaid. `@sonar/scan` stays on its pinned release; the axios override goes when the scanner asks for a fixed axios itself. | GHSA-6746-99mh-37fc is fixed in axios 1.21.0, GHSA-26pv-57r2-4g6r only in 1.22.0, and GHSA-mc5p-3gj7-h877 in es-toolkit 1.53.1 (https://osv.dev/GHSA-26pv-57r2-4g6r and the two others, retrieved 2026-12-24). `@sonar/scan` 5.0.1 pins axios 1.20.0 and its newest release 5.1.0 pins 1.21.0 (https://registry.npmjs.org/@sonar/scan/5.1.0, retrieved 2026-12-24), so the scanner update of pull request 1909 alone leaves the first finding open. axios 1.22.0 no longer depends on proxy-from-env, which the scanner requires itself. |
| OSV-1224/2 | 2026-12-24 | `plugins/grafana-bothy-live/package.json` overrides parse5 to 8.1.1 (with entities 9.0.0, its only dependency), and the lock file takes postcss-selector-parser 7.2.1 inside the `^7.0.0` range of the css-loader plugins. The parse5 override goes when jest-environment-jsdom moves to a jsdom that asks for parse5 8.1.1 or later. | GHSA-wp8c-jm64-5g84 has no fixed 7.x release of parse5, and jsdom 26.1.0 asks for `^7.2.1` (https://registry.npmjs.org/jsdom/26.1.0, retrieved 2026-12-24). parse5 8 is an ES module only; Node 22.12 and later load it through `require`, and the plugin needs Node 22.18. GHSA-67xj-gfww-g738 is fixed in postcss-selector-parser 7.1.8; 7.2.1 is the release of pull request 1911. The jest suite passes, and the production bundle is byte for byte the one of main. |
| OSV-1224/3 | 2026-12-24 | GHSA-5fhc-4v76-7q52 (wcmatch 8.5.2) is accepted until 2027-02-28 in `tools/semgrep/osv-scanner.toml`, the date of the other entries there. | The fix exists only in wcmatch 13.0.0, and Semgrep requires `~=8.3`, also its newest release 1.190.0 (https://pypi.org/pypi/semgrep/json, retrieved 2026-12-24). The slow match needs a pattern with three or more `**` and an untrusted long path: the path patterns of the rules in `.semgrep/` hold at most two after Semgrep adds its own, and the paths are the tracked files of this repository. |

The pull requests 1910 (es-toolkit) and 1911 (postcss-selector-parser) are contained in this
change. Of pull request 1909 only the axios part is, in the newer release; its update of
`@sonar/scan` is a tool change of its own.
