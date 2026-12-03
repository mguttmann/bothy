-- SPDX-License-Identifier: Apache-2.0
-- apps.cards_cutoff_id (V3-80, docs/spec/03-data-model.md apps, docs/decisions.d/V3-RUNS-BOUNDS.md
-- ruling V3-RUNS-BOUNDS/8): a UUIDv7 that app.suspend and app.uninstall write in their unit and
-- that only grows. While it is set, a component of a card of the app whose message ID is below it
-- is not usable (component_inactive), whatever the state of the installation; the job
-- apps.cards_disable disables those components in pages and clears the column after its last
-- page, only when it still holds the job's own cutoff. NULL means no pending disabling.
--
-- Expand only (upgrade.md rules M1 and M3): a nullable column without a default, which the
-- previous binary never reads, added without a table rewrite. No backfill.

-- +goose Up
ALTER TABLE apps ADD COLUMN cards_cutoff_id uuid;

-- +goose Down
ALTER TABLE apps DROP COLUMN cards_cutoff_id;
