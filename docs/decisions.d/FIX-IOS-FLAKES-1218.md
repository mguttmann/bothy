# FIX-IOS-FLAKES-1218 Intermittent iOS integration failures on main

The job "apps (iOS)" failed on main and on pull requests with unchanged client code in two ways:
the share device test timed out in sign-in waiting for E2, and the run graph test of M12 failed
on "A RenderFlex overflowed" in the post list of the channel page below the thread.

A traced run on the hosted simulator showed for the sign-in failure that the onboarding never
started: the controller stayed on the server step, not busy, without a diagnostics entry, while
flutter_test logged that the tap on `e1.connect` "would not hit test on the specified widget"
because a Material of the navigator's overlay was hit first at that moment (which page it belonged to is not known). The one tap after entering the
address was lost.

| No | Date | Ruling | Reason |
|---|---|---|---|
| FIF/1 | 2026-12-18 | `untilStill` of the test support waits until a hit test at the target's centre reaches the target, so `tapWhenEnabled` never taps a covered widget, and the sign-in of the integration tests taps Connect, "Sign in with password" and the submit button through it. A Connect that never reaches E2 names the onboarding state and the diagnostics entries. | A tap that misses is dropped without a retry; waiting for a reachable target removes the race without a fixed delay, and the named state tells a lost tap from a stuck connection the next time. |
| FIF/2 | 2026-12-18 | The post list column has a least height of 320 logical pixels; below it the whole column scrolls. | A page under a closing keyboard is laid out shorter than the head for a few frames; the overflow is a FlutterError that fails an integration test. Above the least height nothing changes, so the head stays fixed on every normal phone and desktop size. |
