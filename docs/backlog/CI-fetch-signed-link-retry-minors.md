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
