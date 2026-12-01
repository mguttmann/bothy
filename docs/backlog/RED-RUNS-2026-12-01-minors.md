# Open minors of the red runs of 2026-12-01 (RED-RUNS-2026-12-01)

Collected while working through the red runs on `main` (issues #1787, #1829, #1843); the next run in
the named area reads and takes them along.

- `build the desktop E2E suites (windows-2025)` of the scheduled run 46578699114 of
  `e2e-desktop.yml` failed once in step `Build (Windows)`: the first `flutter build windows`
  stopped with "Target build_hooks failed : error : Building native assets failed. See the logs
  for more details." (MSB8066), and the second attempt of the same run on the same commit passed,
  as did every earlier scheduled run of the workflow. A flake; its cause is not in the log,
  because `flutter build` prints no output of the failed build hook without `--verbose`. Should it
  come again, run the first build of that step with `--verbose` to see which hook failed.
- `services/server/images/bothy-postgres/Dockerfile`, stage `gosu`: nothing compares
  `GOSU_VERSION` with `ENV GOSU_VERSION` of the base image, so a later base digest with a newer
  gosu would be replaced by the older pinned one without notice. A test that reads the base
  image's environment would close this.
- `tools/ci/trivy-ignore/*.yaml`: an entry accepts its advisory id anywhere in the image, not
  only in the package its statement names; Trivy's `paths` or `purls` could narrow it. Check at
  the expiry of the entries.
- Not covered by `tools/ci/native_assets.py` (RED-RUNS-2026-12-01/7): the release builds of
  `release.yml` (`make -C apps/client release-*`), which run without `make bootstrap-ci`; the
  jobs `desktop-trial-macos`, `desktop-trial-windows`, `mobile-trial-ios` and
  `mobile-trial-android` of `ci.yml` and of `build-verify.yml` and `headless` of
  `e2e-desktop.yml`, which build the apps
  without one of the call sites; a refusal of the release host other than 401, 403 or 618 (a
  5xx, 429 or network error), which `fetch_tools.download` does not try again; `make
  bootstrap-ci` fetches every architecture of the host system, also those the runner does not
  build; and the build hook of `sodium`, which downloads its
  sources from download.libsodium.org (no failure of it seen so far). The Windows build flake of
  `e2e-desktop.yml` above may be the same class; its log does not show the hook's error.
- Not covered by the retry of the Hermes provisioning (RED-RUNS-2026-12-01/8): a refusal of the
  release host other than the listed ones (a 5xx, 429 or network error), a provisioning outside its
  two callers, and the downloads of uv in other places of the repository, which read only the
  package index today.
- `apps (Android API 26)` of run 46692560227 failed once in `share_android_mime_test` with "A
  SemanticsHandle was active at the end of the test" after every step had passed
  (RED-RUNS-2026-12-01B/3); the next main run passed. Should it come again, record the binding's
  semantics state (`SemanticsBinding.instance.semanticsEnabled`) at the start and end of the share
  tests to show whether the platform's accessibility state changed during the native steps.
