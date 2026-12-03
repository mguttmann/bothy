### Added

- Fallback push for urgent hints (13 4.7): a hint of `mention`, `dm`, `run_done`, `run_failed`
  or `input_needed` that goes over the gateway to a device with a push registration now becomes a
  push of the same `nid` when no client of the person acknowledges it within the new key
  `notify.fallback_push_after` (default `5s`, `0` turns it off), so a hint sent to a connection
  that ended a moment before is no longer lost. `notification.created` carries `ack_requested`
  for such hints, the new gateway op `notification.ack {nid}` acknowledges one (people only; only
  a hint the same connection received counts), and the new jobs `notify.fallback_push` and
  `notify.hint_ack` run on the queue `delivery`. Every other kind stays at most once.

### Changed

- An api node writes a person's connection into `gateway_presence` as soon as it goes live, not
  only at the next `cluster.presence_flush_interval`, so a hint decided right after a connect
  reaches it over the gateway.
