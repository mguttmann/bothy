// SPDX-License-Identifier: Apache-2.0

package jobs

import (
	"context"
	stdsync "sync"
	"time"

	"github.com/OWNER/bothy/services/server/internal/kernel/errs"
	"github.com/OWNER/bothy/services/server/internal/platform/jobs"
)

// boundInserter is the jobs.Inserter of the role's job runtime, which every scheduler of this
// package embeds. The use cases are built before the job runtime, so internal/wire binds the
// inserter once the runtime exists (Bind); an insert before that is an internal error. It is safe
// for concurrent use.
type boundInserter struct {
	mu  stdsync.RWMutex
	ins jobs.Inserter
}

// Bind sets the inserter of the job runtime.
func (b *boundInserter) Bind(ins jobs.Inserter) {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.ins = ins
}

// insertTx inserts args in the ambient unit of work of ctx, at or after at (the zero time: as soon
// as the unit commits). Errors: internal before Bind (what names the scheduler), else those of
// InsertTx.
func (b *boundInserter) insertTx(ctx context.Context, what string, args jobs.Args, at time.Time) error {
	b.mu.RLock()
	ins := b.ins
	b.mu.RUnlock()
	if ins == nil {
		return errs.New(errs.CodeInternalError, "runs: the "+what+" scheduler has no job runtime")
	}
	if at.IsZero() {
		return ins.InsertTx(ctx, args, nil)
	}
	return ins.InsertTx(ctx, args, &jobs.InsertOptions{ScheduledAt: at})
}
