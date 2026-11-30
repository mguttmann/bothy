// SPDX-License-Identifier: Apache-2.0

package wire

import (
	"context"
	"errors"

	importerpg "github.com/OWNER/bothy/services/server/internal/importer/adapters/postgres"
)

// importerState is the part of the server state the importer module fills.
type importerState struct {
	// importer is the importer module (M8-03), built in the chat step over chat and identity.
	importer *Importer
	// importFiles is the port files.ImportFiles the importer receives in the chat step and the
	// files step binds to the files module (M8-11).
	importFiles LazyImportFiles
}

// moduleImporter is the name of the module in architecture/modules.yaml.
const moduleImporter = "importer"

// importerWiring wires the importer module into the start step chat, after stats, and its
// participant into the job retention.import. The read-only guard of chat is built in the chat part
// itself (NewChat), over the importer store alone.
func importerWiring() moduleWiring {
	return moduleWiring{
		module: moduleImporter,
		parts:  []part{{order: 1380, restore: restoreRuns, step: moduleChat, start: (*server).startImporter}},
		handlers: func(s *server, h *Handlers) {
			if s.importer != nil {
				s.importer.fillHandlers(h)
			}
		},
		jobs: func(s *server, m *JobModules) error {
			return m.registerRetention(importerpg.NewRetention(s.currentPool()), m.RetentionConfig.ImportAfterCompletion)
		},
	}
}

// startImporter builds the importer module (M8-03) over the pool, the unit of work and recorder of
// audit, the appender of sync, the Authorizer, the import structure of chat and the people of
// identity, (M8-11) the import threads of chat, the imported messages of messaging and the
// lazily bound import files of files, and (M8-06) the earlier sessions of the agent sessions,
// which the runs part built before (order 1320).
func (s *server) startImporter(context.Context) error {
	cfg, err := ImporterConfig(s.values)
	if err != nil {
		return err
	}
	s.mu.Lock()
	pool, a, az, sy, c, id, m, rn := s.pool, s.audit, s.authorizer, s.sync, s.chat, s.identity, s.messaging, s.runs
	s.mu.Unlock()
	if a == nil || az == nil || sy == nil || c == nil || id == nil || m == nil || rn == nil || rn.Sessions == nil {
		return errors.New("wire: the importer needs audit, sync, the Authorizer, chat, identity, messaging and the agent sessions")
	}
	im, err := NewImporter(cfg, pool, a.UoW(), az, ImporterDeps{Audit: a.Recorder(), Events: sy.Appender(), Structure: c.Service,
		People: id.ImportPeople, Threads: c.Service.ImportThreads(), Messages: m.Service.ImportMessages(), Files: &s.importFiles,
		Sessions: rn.Sessions.Service}, s.deps.Clock)
	if err != nil {
		return err
	}
	s.mu.Lock()
	s.importer = im
	s.mu.Unlock()
	return nil
}
