// SPDX-License-Identifier: Apache-2.0

package wire

import "github.com/OWNER/bothy/services/server/internal/platform/config"

// cloudConfigKeys returns the server keys of the account tasks (CA-18, docs/spec/28-cloud-agents.md
// 17.8). Their defaults are only in section 12 of that chapter.
func cloudConfigKeys() []config.Key {
	return []config.Key{
		{Name: "cloud.account_task_max_age", Kind: config.KindDuration, Default: defaultQuarterHour, Min: "1m", Chapter: chapter28,
			Doc: "How long an account task stays open; then it ends as refused with the code expired."},
		{Name: "cloud.account_task_answer_max_age", Kind: config.KindDuration, Default: "5m", Min: defaultTenSeconds, Chapter: chapter28,
			Doc: "How long the code of a sign-in stays in memory for the service that takes it."},
		{Name: "cloud.account_task_answers", Kind: config.KindInt, Default: "5", Min: "1", Chapter: chapter28,
			Doc: "Most codes for one sign-in; a new link after the last one ends the task."},
	}
}
