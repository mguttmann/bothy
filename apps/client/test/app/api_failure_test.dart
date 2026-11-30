// SPDX-License-Identifier: Apache-2.0

// The one failure type of a server call (#1265): the mapping of a problem with its code and
// reason, of no answer, of the login layer and of an error that is no answer at all, and the
// sentence of each kind.

import 'package:api_client/api_client.dart' show ApiProblem, ProblemFieldError;
import 'package:auth/auth.dart' show StepUpCancelled, StepUpUnavailable;
import 'package:client/app/api_failure.dart';
import 'package:dio/dio.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

DioException _answered(ApiProblem problem) => DioException(
  requestOptions: RequestOptions(path: '/v1/x'),
  type: DioExceptionType.badResponse,
  error: problem,
);

DioException _noAnswer() => DioException(
  requestOptions: RequestOptions(path: '/v1/x'),
  type: DioExceptionType.connectionError,
);

void main() {
  final l = lookupAppLocalizations(const Locale('en'));

  test('a problem keeps its code, reason and the whole problem', () {
    const problem = ApiProblem(
      status: 400,
      code: 'validation_failed',
      reason: 'too_long',
      errors: [ProblemFieldError(pointer: '#query/q', code: 'too_long')],
    );
    final failure = apiFailureOf(_answered(problem))!;
    expect(failure.kind, ApiFailureKind.problem);
    expect(failure.code, 'validation_failed');
    expect(failure.reason, 'too_long');
    expect(failure.source?.errors.single.code, 'too_long');
    expect(
      apiFailureText(l, failure),
      problemText(l, 'validation_failed', reason: 'too_long'),
    );
  });

  test('no answer of the server is offline', () {
    final failure = apiFailureOf(_noAnswer())!;
    expect(failure.kind, ApiFailureKind.offline);
    expect(apiFailureText(l, failure), l.newProjectErrOffline);
  });

  test('the login layer: a cancel and a session without step-up', () {
    expect(
      apiFailureOf(const StepUpCancelled())?.kind,
      ApiFailureKind.stepUpCancelled,
    );
    expect(
      apiFailureText(l, apiFailureOf(const StepUpCancelled())!),
      l.newProjectErrStepUp,
    );
    final none = apiFailureOf(const StepUpUnavailable())!;
    expect(
      (none.kind, none.code, none.reason),
      (ApiFailureKind.problem, 'forbidden', 'step_up_not_possible'),
    );
  });

  test(
    'an error that is no answer is unknown, internal_error for a dialog',
    () {
      expect(apiFailureOf(StateError('defect')), isNull);
      final internal = apiFailureOrInternal(StateError('defect'));
      expect(
        (internal.kind, internal.code),
        (ApiFailureKind.problem, 'internal_error'),
      );
      expect(apiFailureText(l, internal), problemText(l, 'internal_error'));
    },
  );

  test('a failure maps to itself, and a ready reason has its sentence', () {
    const failure = ApiFailure.notReady('workspace_exists');
    expect(apiFailureOf(failure), same(failure));
    expect(apiFailureText(l, failure), l.newProjectErrWorkspaceExists);
    expect(
      apiFailureText(l, const ApiFailure.notReady('later_reason')),
      l.newProjectErrNotReady('later_reason'),
    );
  });
}
