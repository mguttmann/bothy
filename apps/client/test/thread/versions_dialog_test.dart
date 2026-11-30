// SPDX-License-Identifier: Apache-2.0

// "View versions" with a failed read (01 3.3; #1265): the sentence names the server's problem
// through the shared failure mapping, and a read without an answer says "unavailable".

import 'dart:async';

import 'package:api_client/api_client.dart' show ApiProblem;
import 'package:client/thread/thread_reads.dart' show Revision;
import 'package:client/thread/versions_dialog.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:l10n/l10n.dart';

import '../support/thread_fixtures.dart';
import '../support/widgets.dart';

Future<void> _pump(WidgetTester tester, Object error) async {
  final read = Completer<List<Revision>>();
  final versions = read.future;
  await tester.pumpWidget(
    hostScreen(
      Scaffold(
        body: VersionsDialog(
          message: msg(1, text: 'Now', edited: true, version: 2),
          versions: versions,
        ),
      ),
    ),
  );
  read.completeError(error);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('a refused read names the problem', (tester) async {
    await _pump(
      tester,
      DioException(
        requestOptions: RequestOptions(path: '/v1/messages/x/revisions'),
        type: DioExceptionType.badResponse,
        error: const ApiProblem(status: 403, code: 'forbidden'),
      ),
    );
    expect(
      find.text(en.messageVersionsFailed(problemText(en, 'forbidden'))),
      findsOneWidget,
    );
  });

  testWidgets('a read without an answer is unavailable', (tester) async {
    await _pump(
      tester,
      DioException(
        requestOptions: RequestOptions(path: '/v1/messages/x/revisions'),
        type: DioExceptionType.connectionError,
      ),
    );
    expect(
      find.text(en.messageVersionsFailed(problemText(en, 'unavailable'))),
      findsOneWidget,
    );
  });
}
