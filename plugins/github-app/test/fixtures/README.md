# Fixtures of the GitHub app tests

The webhook payloads of the tests follow the GitHub webhook documentation (brief M2-49 Design
note 17, RK-83): https://docs.github.com/en/webhooks/webhook-events-and-payloads. Each file under
`github/` carries only the members the app reads (Design note 6: `action`, `repository.full_name`,
`sender.login`, the number, title, `html_url` and body of the issue or pull request, `merged`, the
comment's `id`, `html_url` and `body`, the review's `html_url`, `body` and `state`), with the
values of the documented example of the same event. Repository and logins are the example values
of the project (`example-org/widgets`, Alex, Sam, Robin); `test/helpers/fixtures.ts` loads a file
by event and action, and a test changes only the repository name, numbers and IDs (`retarget`).

| File | Event and action |
|---|---|
| `github/issues.opened.json`, `issues.closed.json`, `issues.reopened.json` | `issues` |
| `github/issue_comment.created.json` | `issue_comment` `created` on an issue |
| `github/issue_comment.created.pull_request.json` | `issue_comment` `created` on a pull request (`issue.pull_request` set) |
| `github/pull_request.opened.json`, `pull_request.closed.json`, `pull_request.reopened.json` | `pull_request` |
| `github/pull_request.closed.merged.json` | `pull_request` `closed` with `merged` true |
| `github/pull_request_review.submitted.json`, `pull_request_review.dismissed.json` | `pull_request_review` (`dismissed` is not handled) |
| `github/ping.json` | `ping` |

Source of the values: the examples of the package `@octokit/webhooks-examples` 7.6.1 (license
MIT), which scraped the documentation page, retrieved from the npm registry on 2026-10-25. The
package was a dev dependency until 2026-11-30; it is deprecated in the registry ("Package no longer
supported"), so the values now live in these files and the package is gone. The page itself was
not opened from the build environment, whose only network access is package downloads. When GitHub
changes a format or a signature (RK-83), update these files and name the new date here.
