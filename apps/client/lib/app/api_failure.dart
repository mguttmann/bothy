// SPDX-License-Identifier: Apache-2.0

/// The client's failure of a server call (AUD-PKG-Q10-client-lists-sync, #1265): one neutral
/// type with one mapping from the errors of the generated client and the login layer, and the
/// sentences that name it. Features (new project, project readiness, delete, search, the
/// versions dialog) map through [apiFailureOf] instead of reading the problem body by hand.
library;

import 'package:api_client/api_client.dart' show ApiProblem;
import 'package:auth/auth.dart' show AuthException, StepUpUnavailable;
import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:l10n/l10n.dart';

import 'project_binding.dart' show readyReasonText;

/// How a server call failed.
enum ApiFailureKind {
  /// The server refused the request with a problem [ApiFailure.code].
  problem,

  /// The person cancelled the step-up prompt, or the login layer lost the session.
  stepUpCancelled,

  /// No answer from the server.
  offline,

  /// The runner reported the ready reason [ApiFailure.code] of a project binding (09 18.12).
  notReady,
}

/// The failure of a server call; ports throw it, flows and dialogs keep it.
@immutable
final class ApiFailure implements Exception {
  /// A problem of the server with its [code] and optional [reason]; [source] is the whole
  /// problem when the server sent one (field errors, `Retry-After`).
  const ApiFailure.problem(String this.code, {this.reason, this.source})
    : kind = ApiFailureKind.problem;

  /// The step-up prompt was cancelled.
  const ApiFailure.stepUpCancelled()
    : kind = ApiFailureKind.stepUpCancelled,
      code = null,
      reason = null,
      source = null;

  /// The server did not answer.
  const ApiFailure.offline()
    : kind = ApiFailureKind.offline,
      code = null,
      reason = null,
      source = null;

  /// The runner reported the ready reason [code].
  const ApiFailure.notReady(String this.code)
    : kind = ApiFailureKind.notReady,
      reason = null,
      source = null;

  /// The kind.
  final ApiFailureKind kind;

  /// The problem code or the ready reason, or null.
  final String? code;

  /// The problem's `reason`, or null.
  final String? reason;

  /// The problem of the server, or null.
  final ApiProblem? source;

  @override
  String toString() => 'ApiFailure($kind, $code)';
}

/// The [ApiFailure] of [error] of a server call, or null for an error that is no answer of the
/// server or the login layer (a defect of the app; the caller decides, see
/// [apiFailureOrInternal]).
///
/// An [ApiFailure] stays as it is. A session without any step-up method ([StepUpUnavailable],
/// for example a Windows device without a local account) is the server's `403 forbidden` with
/// reason `step_up_not_possible`; another error of the login layer (a cancelled step-up, a lost
/// session) is [ApiFailureKind.stepUpCancelled]; a `DioException` that carries the server's
/// problem is [ApiFailureKind.problem] with its code and reason, any other `DioException` (no
/// connection, a timeout) is [ApiFailureKind.offline].
///
/// Example: `apiFailureOf(dioErrorWith404)` is `ApiFailure.problem('not_found')`.
ApiFailure? apiFailureOf(Object error) {
  if (error is ApiFailure) return error;
  final own = error is DioException ? error.error : error;
  if (own is StepUpUnavailable) {
    return const ApiFailure.problem(
      'forbidden',
      reason: 'step_up_not_possible',
    );
  }
  if (own is AuthException) return const ApiFailure.stepUpCancelled();
  if (error is! DioException) return null;
  final problem = ApiProblem.of(error);
  if (problem == null) return const ApiFailure.offline();
  return ApiFailure.problem(
    problem.code,
    reason: problem.reason,
    source: problem,
  );
}

/// [apiFailureOf] of [error], or `internal_error` for an error that is no answer of the server,
/// so a dialog always has a sentence to show.
ApiFailure apiFailureOrInternal(Object error) =>
    apiFailureOf(error) ?? const ApiFailure.problem('internal_error');

/// The sentence of [failure]: no answer, a cancelled step-up, the problem text of 06 5, or the
/// sentence of a ready reason ([readyReasonText]).
String apiFailureText(AppLocalizations l, ApiFailure failure) =>
    switch (failure.kind) {
      ApiFailureKind.offline => l.newProjectErrOffline,
      ApiFailureKind.stepUpCancelled => l.newProjectErrStepUp,
      ApiFailureKind.problem => problemText(
        l,
        failure.code ?? '',
        reason: failure.reason,
      ),
      ApiFailureKind.notReady => readyReasonText(l, failure.code ?? ''),
    };
