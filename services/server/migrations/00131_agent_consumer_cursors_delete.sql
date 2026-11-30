-- SPDX-License-Identifier: Apache-2.0
-- The cleanup of idle consumer cursors (AUD-PKG-Q12-server-gateway-notify-terminal, finding
-- srv-gateway-sync-10): bothy_app gets DELETE on agent_consumer_cursors for the class job
-- retention.security, which removes the rows of consumers not written for sync.event_retention
-- whose next event has left the event log (03 agent_consumer_cursors, 20 section 4.1). Their
-- events are gone, so a new cursor at the head is where a resync would lead anyway; a row whose
-- position is still in the log stays. The name is free again under the bound agent.max_consumers
-- (04 section 15.1). Only the module agents deletes the rows (03 principle 12).

-- +goose Up
GRANT DELETE ON agent_consumer_cursors TO bothy_app;

-- +goose Down
REVOKE DELETE ON agent_consumer_cursors FROM bothy_app;
