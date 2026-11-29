# Minors of V1-14 (own sign-in methods)

Collected, not fixed on their own; the next run in `apps/console` (session) or `packages/admin_ui`
(`MySignInView`) reads and takes them along.

- `_completeLink` (`apps/console/lib/session/console_controller.dart`) stores the link result and
  sets the route to Sign-in after `completeIdentityLink` returns, without checking that the
  session that started it is still signed in. A logout while the call is pending resets the
  route, and the completion then sets it to Sign-in again and keeps the result for the next login
  in the tab. Not reproduced; a check of `_state is ConsoleSignedIn` (or a session generation)
  after the await would close it (CodeRabbit on #1795).
- A link that completes while the page Sign-in is already open is not shown: the page reads the
  result with `takeLinkResult` only when it mounts, and the route assignment to the same page
  does not mount it again, so the result waits for the next visit. Not reproduced; the page
  could listen to the controller and take the result when it appears (CodeRabbit on #1795).
