# FLAKE-HERMES-FOLLOWUP-END Hermes adapter: a follow-up at the end of an order

`test_a_follow_up_and_an_end_at_the_same_time` failed once in CI (pull request run 53245884607): the
follow-up was neither steered nor a turn of its own. Delaying the adapter's read of the follow-up by
0.1 s gives the same result: the run had ended, because its settle time in the test is 0.2 s, and the
follow-up stayed `queued`. That is the specified way (09 7): the server's follow-on run takes it.

| No | Date | Ruling | Reason |
|---|---|---|---|
| FHFE/1 | 2027-01-02 | The test holds the run open with a second order until the follow-up is answered, and its fake Hermes tells whether a turn runs, as Hermes does. The adapter does not change. | The test is about a follow-up of an open run, and now no delay can end the run before it. Without the busy state the fake let a late follow-up be steered into a turn that had ended. |
