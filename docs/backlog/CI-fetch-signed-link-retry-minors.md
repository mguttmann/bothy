# Open minors of the signed release link retry (CI-fetch-signed-link-retry)

Collected minors of the review of CI-fetch-signed-link-retry; the next run in the area of
`tools/bin` reads and takes them along.

- `fetch_tools.py fetch` still ends with an `HTTPError` traceback when every try fails: `main`
  catches only `LockError` and `FetchError`. A one-line error with exit 1 would read better in
  the CI log.
- `test_checksum_still_decides_after_a_fresh_signature` calls `_get_with_fresh_signature`
  directly, because the test server speaks only http; the https check of `download` in front of
  the retry is not run over a socket.
- A 401 or 403 after any redirect counts as a refused signature, also after a redirect on the
  same host (a renamed repository); such a real refusal costs the bounded extra tries.
- `str(exc.url or url)`: the fallback never runs, `HTTPError` always carries `url`.
- The shell downloaders of the installer do not fetch an expired signed link again:
  `infra/compose/install.sh` calls `curl -fsSL` without `--retry`, and
  `infra/tofu/modules/generic-vm/files/bothy-setup.sh` uses `--retry 5` without
  `--retry-all-errors`, so curl gives up on 618, 401 and 403. `--retry 3 --retry-all-errors`
  would cover them; the sha256 and cosign checks stay as they are.
- Not covered by `fetch_tools.download`: the `ADD --checksum` of `tools/scancode/Dockerfile`
  fetches the ScanCode release asset through BuildKit, without a retry on 618 (job `scancode`
  of `release.yml` only, not the pull request CI). A failure there costs a rerun of that job.
- The tests of `_download` in portability, android and apple replace `fetch_tools.download`
  and check the wiring only; the retry itself is tested in `tools/bin/tests`.
