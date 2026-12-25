# Open minors of FIX-IOS-FLAKES-1218

Minors without a fix from the red team of the intermittent iOS integration fixes; the next run
in the post list or the integration test support reads and takes them along.

- `apps/client/lib/forum/post_list_column.dart`: when the height crosses the least height of
  320, the LayoutBuilder swaps the tree, the list is built again and starts at the controller's
  initial offset (a scrolled list goes back to the top, for example when a small phone turns to
  landscape, if the channel page falls below 320 there; not checked).
- The least height of 320 is a fixed value, the head is not measured; a head taller than 320 at
  a large text scale would overflow again (hypothetical, the text scaling tests are green).
- The fix of the missed tap on Connect (FIF/1) is proven by a widget test; a CI run that hit the
  race with the fix in place has not been observed yet. Which page's Material covered Connect is
  not known.
- `docs/decisions.d/FIX-IOS-FLAKES-1218.md` line 10 is wrapped unevenly.
- The wait for a still, reachable target covers only taps through `tapWhenEnabled` (or
  `TestApp.tap`). The integration tests still call `tester.tap` directly in many places; a tap
  right after a route transition can miss there the same way (seen once more for "Log out" on
  macOS in the CI of this change, now routed through `TestApp.tap`). Move such taps over when a
  test in that area is touched.
- The run graph test of M12 failed once more on "A RenderFlex overflowed" in the job "apps (iOS)" of
  a pull request that does not touch the view (2026-12-25): 51 pixels at 390 x 751, by its creator
  chain a column of a phone page, probably the chat page M3 (`HistoryColumn`), for which FIF/2 set
  no least height. Not reproduced locally.
