-- SPDX-License-Identifier: Apache-2.0
-- Cloud agents (CA-17, CA-18, R-DM-66, docs/spec/28-cloud-agents.md 16 and 17): the switches cloud
-- or local, the wishes of the owner, the accounts with their usage history, the cloud sessions and
-- the log, exactly as docs/spec/03-data-model.md section 4.17 states them. Never a token, a login,
-- an email address or an ID of the provider's account.
--
-- New tables: their checks are valid at once and their indexes are built in the same transaction,
-- because no row and no writer exists yet (upgrade.md rules M4 and M5 protect existing tables).
-- cloud_settings has exactly one row, inserted here with the behavior of before: everything local.

-- +goose Up
CREATE TABLE cloud_settings (
    id                       smallint    NOT NULL DEFAULT 1,
    starts_paused            boolean     NOT NULL DEFAULT false,
    default_place            text        NOT NULL DEFAULT 'local',
    max_sessions             integer,
    max_sessions_per_account integer     NOT NULL DEFAULT 15,
    max_orders_per_run       integer,
    max_orders_per_day       integer,
    version                  bigint      NOT NULL DEFAULT 1,
    updated_at               timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (id),
    CONSTRAINT cloud_settings_single_check CHECK (id = 1),
    CONSTRAINT cloud_settings_default_place_check CHECK (default_place IN ('cloud', 'local')),
    CONSTRAINT cloud_settings_limits_check CHECK (max_sessions >= 1 AND max_sessions_per_account >= 1
        AND max_orders_per_run >= 1 AND max_orders_per_day >= 1)
);
INSERT INTO cloud_settings (id) VALUES (1);

-- No row for a channel or thread means: inherit.
CREATE TABLE cloud_places (
    id         uuid        NOT NULL,
    channel_id uuid,
    thread_id  uuid,
    place      text        NOT NULL,
    reason     text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY (channel_id) REFERENCES channels (id) ON DELETE RESTRICT,
    FOREIGN KEY (thread_id) REFERENCES threads (id) ON DELETE RESTRICT,
    CONSTRAINT cloud_places_channel_id_key UNIQUE (channel_id),
    CONSTRAINT cloud_places_thread_id_key UNIQUE (thread_id),
    CONSTRAINT cloud_places_target_check CHECK (num_nonnulls(channel_id, thread_id) = 1),
    CONSTRAINT cloud_places_place_check CHECK (place IN ('cloud', 'local')),
    CONSTRAINT cloud_places_reason_check CHECK (char_length(reason) BETWEEN 1 AND 200)
);

CREATE TABLE cloud_accounts (
    id                  uuid        NOT NULL,
    label               text        NOT NULL,
    cloud_enabled       boolean     NOT NULL,
    local_login         text        NOT NULL,
    local_login_since   timestamptz NOT NULL,
    paused              boolean     NOT NULL DEFAULT false,
    next_account        boolean     NOT NULL DEFAULT false,
    usage_read_at       timestamptz,
    five_hour_percent   integer,
    five_hour_resets_at timestamptz,
    seven_day_percent   integer,
    seven_day_resets_at timestamptz,
    login_expires_at    timestamptz,
    updated_at          timestamptz NOT NULL DEFAULT now(),
    removed_at          timestamptz,
    PRIMARY KEY (id),
    -- A label is a name the owner chose; an email address has an @ and is refused.
    CONSTRAINT cloud_accounts_label_check CHECK (char_length(label) BETWEEN 1 AND 64 AND strpos(label, '@') = 0),
    CONSTRAINT cloud_accounts_local_login_check CHECK (local_login IN ('none', 'available', 'active')),
    -- A removed account stays only for the owner's pause, which holds again when it comes back.
    CONSTRAINT cloud_accounts_removed_check CHECK (removed_at IS NULL OR (paused AND local_login = 'none')),
    CONSTRAINT cloud_accounts_five_hour_check CHECK (five_hour_percent BETWEEN 0 AND 100),
    CONSTRAINT cloud_accounts_seven_day_check CHECK (seven_day_percent BETWEEN 0 AND 100),
    CONSTRAINT cloud_accounts_usage_check CHECK (usage_read_at IS NOT NULL OR
        num_nonnulls(five_hour_percent, five_hour_resets_at, seven_day_percent, seven_day_resets_at) = 0)
);

-- The local machines have one login at a time.
CREATE UNIQUE INDEX cloud_accounts_active_login_key ON cloud_accounts (local_login) WHERE local_login = 'active';
-- At most one account is the next one.
CREATE UNIQUE INDEX cloud_accounts_next_account_key ON cloud_accounts (next_account) WHERE next_account;

-- One row per account and hour with a reading: the highest used share of each window.
CREATE TABLE cloud_account_usage (
    id                uuid        NOT NULL,
    account_id        uuid        NOT NULL,
    hour              timestamptz NOT NULL,
    five_hour_percent integer,
    seven_day_percent integer,
    PRIMARY KEY (id),
    FOREIGN KEY (account_id) REFERENCES cloud_accounts (id) ON DELETE CASCADE,
    CONSTRAINT cloud_account_usage_account_hour_key UNIQUE (account_id, hour),
    CONSTRAINT cloud_account_usage_five_hour_check CHECK (five_hour_percent BETWEEN 0 AND 100),
    CONSTRAINT cloud_account_usage_seven_day_check CHECK (seven_day_percent BETWEEN 0 AND 100)
);
CREATE INDEX cloud_account_usage_hour_idx ON cloud_account_usage (hour, id);

-- account_id has no foreign key: a session stays in the list after its account was removed.
CREATE TABLE cloud_sessions (
    id          uuid        NOT NULL,
    state       text        NOT NULL,
    state_since timestamptz NOT NULL,
    thread_id   uuid,
    account_id  uuid,
    branch      text,
    session_ref text,
    pull_request_url text,
    -- The wishes of the owner about this session, and the message in doubt one of them answers.
    stop_requested_at  timestamptz,
    unclear_message_id text,
    send_again         boolean,
    -- When the owner put the end away; it holds for the present state only.
    dismissed_at       timestamptz,
    changed_at  timestamptz NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY (thread_id) REFERENCES threads (id) ON DELETE RESTRICT,
    -- The states of 28 section 10 and unknown.
    CONSTRAINT cloud_sessions_state_check CHECK (state IN (
        'waiting_place', 'waiting_account', 'account_blocked', 'clock_unknown', 'starts_paused',
        'not_prepared', 'launching', 'launch_failed', 'unknown_dialog', 'starting', 'working', 'sending',
        'message_unclear', 'unreadable', 'settling', 'importing', 'waiting_agent', 'client_missing',
        'limit_reached', 'login_expired', 'paid_usage_on', 'machine_lost', 'finished',
        'finished_without_marker', 'import_failed', 'limit_too_long', 'records_broken', 'result_refused',
        'stopping', 'stopped', 'platform_tools', 'out_of_time', 'unknown')),
    -- The characters one by one: a class such as [:space:] would also mean the spaces of Unicode.
    CONSTRAINT cloud_sessions_branch_check CHECK (branch ~ '^[^\u0001-\u0020\u007f~^:?*\\@[]{1,255}$'),
    CONSTRAINT cloud_sessions_session_ref_check CHECK (session_ref ~ '^session_[A-Za-z0-9_-]{1,128}$'),
    CONSTRAINT cloud_sessions_pull_request_url_check CHECK (char_length(pull_request_url) <= 1024 AND pull_request_url ~ '^https://[!-~]+$'),
    CONSTRAINT cloud_sessions_unclear_message_id_check CHECK (unclear_message_id IS NULL OR
        (unclear_message_id ~ '^[0-9a-f]{32}$' AND state = 'message_unclear')),
    CONSTRAINT cloud_sessions_send_again_check CHECK (send_again IS NULL OR unclear_message_id IS NOT NULL)
);
CREATE INDEX cloud_sessions_created_at_idx ON cloud_sessions (created_at DESC, id DESC);
CREATE INDEX cloud_sessions_thread_idx ON cloud_sessions (thread_id, created_at DESC, id DESC) WHERE thread_id IS NOT NULL;
CREATE INDEX cloud_sessions_updated_at_idx ON cloud_sessions (updated_at, id);

-- subject_id has no foreign key: an entry outlives its session and its account.
CREATE TABLE cloud_log_entries (
    id          uuid        NOT NULL,
    occurred_at timestamptz NOT NULL,
    action      text        NOT NULL,
    subject     text        NOT NULL,
    subject_id  uuid,
    code        text        NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT cloud_log_entries_action_check CHECK (action IN ('started', 'changed', 'stopped')),
    CONSTRAINT cloud_log_entries_subject_check CHECK (subject IN ('session', 'account', 'service')),
    CONSTRAINT cloud_log_entries_subject_id_check CHECK ((subject = 'service') = (subject_id IS NULL)),
    CONSTRAINT cloud_log_entries_code_check CHECK (code ~ '^[a-z][a-z0-9_]{0,63}$')
);
CREATE INDEX cloud_log_entries_occurred_at_idx ON cloud_log_entries (occurred_at DESC, id DESC);

-- What the owner wants done with an account. The code of a sign-in is never stored here: it stays in
-- the memory of the server until the service that opened the sign-in takes it. account_id and
-- service_id have no foreign key: a task outlives its account and its service.
CREATE TABLE cloud_account_tasks (
    id              uuid        NOT NULL,
    kind            text        NOT NULL,
    account_id      uuid,
    label           text,
    state           text        NOT NULL DEFAULT 'waiting',
    code            text,
    service_id      uuid,
    link            text,
    link_expires_at timestamptz,
    answers         integer     NOT NULL DEFAULT 0,
    -- SHA-256 of the links whose code was taken; none of them asks the owner again.
    used_links      bytea[]     NOT NULL DEFAULT '{}',
    created_at      timestamptz NOT NULL,
    expires_at      timestamptz NOT NULL,
    updated_at      timestamptz NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT cloud_account_tasks_kind_check CHECK (kind IN ('activate', 'remove', 'sign_in', 'add')),
    CONSTRAINT cloud_account_tasks_target_check CHECK ((kind = 'add') = (label IS NOT NULL) AND (kind = 'add' OR account_id IS NOT NULL)),
    CONSTRAINT cloud_account_tasks_label_check CHECK (char_length(label) BETWEEN 1 AND 64 AND strpos(label, '@') = 0),
    CONSTRAINT cloud_account_tasks_state_check CHECK (state IN ('waiting', 'link', 'checking', 'done', 'refused')),
    CONSTRAINT cloud_account_tasks_code_check CHECK ((state = 'refused') = (code IS NOT NULL) AND (code IS NULL OR code ~ '^[a-z][a-z0-9_]{0,63}$')),
    -- The link stays no longer than the owner needs it.
    CONSTRAINT cloud_account_tasks_link_check CHECK ((state = 'link') = (link IS NOT NULL) AND (state = 'link') = (link_expires_at IS NOT NULL)
        AND (link IS NULL OR (kind IN ('sign_in', 'add') AND char_length(link) <= 2048 AND link ~ '^https://')))
);
CREATE INDEX cloud_account_tasks_created_at_idx ON cloud_account_tasks (created_at DESC, id DESC);

-- One row per reporting app: its version, how often it reports, and what it warns about.
CREATE TABLE cloud_services (
    id                      uuid        NOT NULL,
    version                 text,
    report_interval_seconds integer,
    alerts                  jsonb       NOT NULL DEFAULT '[]',
    updated_at              timestamptz NOT NULL,
    PRIMARY KEY (id),
    CONSTRAINT cloud_services_version_check CHECK (version ~ '^[0-9A-Za-z.+_-]{1,64}$'),
    CONSTRAINT cloud_services_report_interval_check CHECK (report_interval_seconds BETWEEN 1 AND 86400),
    CONSTRAINT cloud_services_alerts_check CHECK (jsonb_typeof(alerts) = 'array')
);
CREATE INDEX cloud_services_updated_at_idx ON cloud_services (updated_at, id);

GRANT SELECT, UPDATE ON cloud_settings TO bothy_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON cloud_places, cloud_accounts, cloud_account_usage, cloud_sessions,
    cloud_account_tasks, cloud_services TO bothy_app;
GRANT SELECT, INSERT, DELETE ON cloud_log_entries TO bothy_app;

-- +goose Down
DROP TABLE cloud_services;
DROP TABLE cloud_account_tasks;
DROP TABLE cloud_log_entries;
DROP TABLE cloud_sessions;
DROP TABLE cloud_account_usage;
DROP TABLE cloud_accounts;
DROP TABLE cloud_places;
DROP TABLE cloud_settings;
