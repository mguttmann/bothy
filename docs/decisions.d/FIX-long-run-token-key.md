# FIX-long-run-token-key A run that outlives a rotation of the invocation key keeps its token

A run that had worked for two days got `403 invocation_token_invalid` with `reason: invalid` on
every request about two minutes after the scheduled rotation of the invocation signing key,
together with every other run started before it. The server had not ended the run. SR9 (07) lets a
run present the token it started with until its end and ignores the expiry; 09 4.5 retired the key
once the validity of a token plus the leeway had passed. The adapter took the refusal for a
refused patch, so the runtime worked on in a run no request of which could succeed, and the end of
the run was refused as well.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-LRTK-1 | 2026-12-28 | A retiring key of the purpose `invocation` becomes `retired` only when its window has passed and no active run was queued before the end of the window. `instance.key_rotation` reads the time the oldest active run was queued through the new port `KeyUse` of the module `instance`, which the runs module answers. | The set of keys then follows what SR9 accepts. A longer fixed window would only move the fault to a longer run. Renewing the token of a running run would be a new operation in the API and in every adapter. |
| D-LRTK-2 | 2026-12-28 | The emergency rotation still retires every key at once. | It answers a leaked key; the working runs end by D-LRTK-3. |
| D-LRTK-3 | 2026-12-28 | `invalid` on a patch of a started run that does not wait for input ends the work in the SDKs: the patcher stops, the handle is cancelled, and the run ends `failed` with `invalid_invocation_token`. The Claude Code runner ends such a run too, instead of leaving it as one the server ended (D-M2-35-6). | The run is active on the server, so nothing else would end it, and until then every message of the thread is a follow-up of a run that cannot work. |
| D-LRTK-4 | 2026-12-28 | Only `run.finish` is repeated without the header, never an answer or another request. | Ending the own run needs no right of a person; an answer without the header would leave the intersection of SR9. |
