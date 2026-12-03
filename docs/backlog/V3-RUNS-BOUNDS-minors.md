# Minors of V3-RUNS-BOUNDS and BRANDING-WIN-RC

Collected from the reviews of the change that finished V3-80 and fixed the Windows branding
header; not fixed on their own. The next run in `internal/apps`, `internal/runs` or the
Windows runner and `tools/distribution` reads and takes them along.

- `apps.cards_disable` that River discards after its last attempt leaves `apps.cards_cutoff_id`
  set for good: old cards of the app that it reactivates stay refused (the safe direction), and
  only an error line of the job says so.
- Each page of `DisableAuthoredPage` reads the unbound cards of every author below the cutoff
  and filters by author afterwards (the author lives in messaging); a page is bounded, the
  whole job grows with all older app cards (V3-RUNS-BOUNDS/8).
- A server of the previous release that handles `app.suspend` during a rolling upgrade sets no
  cutoff, so the window until the job reached a card is open only then.
- BRANDING-WIN-RC/1 names the search order of the resource compiler as the cause; a stale
  incremental Windows build (a generated `branding.h` created after the first build does not
  trigger the resource compiler again) gives the same symptom. The release step and its trial
  catch both through the check of the version resource; a local incremental build does not.
- Data written by a Windows build with the wrong names lies in
  `%APPDATA%\ExampleChat\ExampleChat`; `windows/runner/legacy_data_dir.h` copies only from the
  folder of the template name, so a fixed build does not take it over.
- `tools/distribution/windows.py`: a branding without `app_name` gives the trial the name
  `Trial` instead of an error, and a failure of `write_native_branding` in the `finally` of the
  trial hides the step error before it.
- `_expectWindowsBrandingOrder` in `apps/client/test/tool/branding_defines_test.dart` reads only
  quoted `target_include_directories` entries with `PRIVATE`; another form of an include folder
  would pass unseen.
- `cards.componentsReady` in `services/server/internal/runs/app/components.go` always returns
  nil, so the error branch after it in `DisableAuthoredPage` (and in its other callers) is dead
  code that no test can reach; drop the check or give it a real condition.
