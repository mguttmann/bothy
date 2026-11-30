-- SPDX-License-Identifier: Apache-2.0
-- The liveness of the api nodes that write gateway_presence (AUD-PKG-Q12-server-gateway-notify-
-- terminal, finding srv-gateway-sync-7): gateway_presence_nodes exactly as
-- docs/spec/03-data-model.md section 4.16 states it. One row per node, refreshed every
-- cluster.presence_flush_interval, so a node writes only the rows of gateway_presence that changed
-- instead of every row with a fresh updated_at; the reader joins the node row and ignores the rows
-- of a node not refreshed within cluster.presence_ttl. UNLOGGED like gateway_presence: after a
-- crash of the database both tables are empty, and a node that finds its row missing writes all its
-- rows again. No foreign key; retention class transient (a node deletes its row on an orderly
-- shutdown, and the row of a node that stopped is deleted with its presence rows after
-- cluster.presence_ttl).
--
-- Grants (migrations/README.md, grant rule): bothy_app may read, insert, update and delete.

-- +goose Up
CREATE UNLOGGED TABLE gateway_presence_nodes (
    node_id    uuid        NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (node_id)
);

GRANT SELECT, INSERT, UPDATE, DELETE ON gateway_presence_nodes TO bothy_app;

-- +goose Down
DROP TABLE gateway_presence_nodes;
