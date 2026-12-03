# V3-NOTIFY-FALLBACK minors

Minors of the fallback push (13 4.7) left for the next run in the notify or gateway area.

- A retried `notify.gateway_send` after its `notify.fallback_push` already completed inserts the
  fallback again (River uniqueness ignores finalized jobs), so the `nid` can be pushed twice; the
  collapse ID and tag replace the notification. Not reproduced.
- In maintenance mode (`read_only`) the unit of work of `Push.Acknowledge` is read only, so an
  acknowledgement fails and the hint is pushed in addition. Not reproduced.
- No end-to-end test of the acknowledgement with separate `api` and `worker` roles; role `all`
  (`TestServeAll_FallbackPush`) and the cross-node gateway test cover the parts.
- The desktop notification flow writes once and relies on the presence flush on live; a flush
  deferred by `KickGap` after an earlier end could delay the row. Not reproduced.
