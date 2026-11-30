// SPDX-License-Identifier: Apache-2.0

/// Values of a project binding that several features share (new project, the project banner of
/// a forum): the adapter kind that can serve a project (09 18.16) and the sentences of the
/// ready reasons the runner reports (09 18.12).
library;

import 'package:l10n/l10n.dart';

/// The `adapter_kind` of an agent that can serve a project (09 18.16).
const String codeRunnerAdapterKind = 'code_runner';

/// The sentence of the ready reason [code] the runner reported for a project binding
/// (09 18.12); an unknown reason names its code.
String readyReasonText(AppLocalizations l, String code) => switch (code) {
  'workspace_exists' => l.newProjectErrWorkspaceExists,
  'clone_failed' => l.newProjectErrCloneFailed,
  'init_failed' => l.newProjectErrInitFailed,
  'provision_timeout' => l.newProjectErrTimeout,
  'provision_refused' => l.newProjectErrRefused,
  'workspace_missing' => l.newProjectErrMissing,
  'not_a_git_worktree' => l.newProjectErrNotGit,
  'not_writable' => l.newProjectErrNotWritable,
  'outside_root' => l.newProjectErrOutsideRoot,
  _ => l.newProjectErrNotReady(code),
};
