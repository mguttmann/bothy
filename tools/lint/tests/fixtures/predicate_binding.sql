-- SPDX-License-Identifier: Apache-2.0
-- Fixture of sql_visibility (audit finding ci-gates-13): the predicate binds to a content table.

-- name: UnionOneBranch :many
SELECT id FROM threads WHERE channel_id = ANY(@visible::uuid[])
UNION ALL
SELECT id FROM messages WHERE thread_id = @thread_id;

-- name: ForeignAlias :many
SELECT m.id FROM messages m
JOIN grants g ON g.principal_id = @principal_id
WHERE g.channel_id = ANY(@visible::uuid[]);

-- name: UnknownAlias :many
SELECT m.id FROM messages m WHERE x.channel_id = ANY(@visible::uuid[]);

-- name: UnionBothBranches :many
SELECT id FROM threads WHERE channel_id = ANY(@visible::uuid[])
UNION ALL
SELECT m.id FROM messages m WHERE m.channel_id = ANY(@visible::uuid[]);

-- name: JoinedByEquality :many
SELECT st.* FROM user_space_states st
JOIN spaces sp ON sp.id = st.space_id
WHERE st.user_id = @user_id AND st.space_id = ANY(@visible::uuid[]);

-- name: UnionInsideSubquery :many
SELECT t.id FROM threads t
WHERE t.channel_id = ANY(@visible::uuid[])
  AND t.id IN (SELECT thread_id FROM mentions UNION SELECT thread_id FROM messages);
