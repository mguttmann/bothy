// SPDX-License-Identifier: Apache-2.0

// The close of the services of an instance is one close: the app begins it without waiting when
// it quits, and a later caller (a test that deletes the data folder; Windows refuses to delete
// an open database file) waits for that same close instead of starting a second one.

import 'dart:io';

import 'package:client/app/bootstrap.dart';
import 'package:client/app/discovery.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:flutter_test/flutter_test.dart';
import 'package:local_store/local_store.dart';

import '../support/fakes.dart';

void main() {
  late Directory root;

  setUp(() async => root = await Directory.systemTemp.createTemp('close'));
  tearDown(() async {
    if (await root.exists()) await root.delete(recursive: true);
  });

  test('every close call returns the one close begun first', () async {
    final services = await InstanceServices.open(
      testPorts(dataRoot: root),
      InstanceInfo(
        address: Uri.parse('https://chat.example.com'),
        instanceId: '0193f2a7-0000-7000-8000-0000000000ab',
        productName: 'Team Chat',
      ),
    );
    final begun = services.close();
    final later = services.close();
    expect(identical(begun, later), isTrue);
    await later;
    expect(identical(services.close(), begun), isTrue);
  });

  test('a failure after the database opened closes it again', () async {
    LocalDatabase? opened;
    var protects = 0;
    final ports = testPorts(
      dataRoot: root,
      // The second protection runs after the database opened (15 6.3).
      protectFiles: (_) async {
        if (++protects == 2) throw PlatformException(code: 'protect_failed');
      },
      openDatabase: (file, keys) async => opened = await openLocalStore(
        file: file,
        keys: keys,
        inBackground: false,
      ),
    );
    await expectLater(
      InstanceServices.open(
        ports,
        InstanceInfo(
          address: Uri.parse('https://chat.example.com'),
          instanceId: '0193f2a7-0000-7000-8000-0000000000ac',
          productName: 'Team Chat',
        ),
      ),
      throwsA(isA<PlatformException>()),
    );
    expect(opened, isNotNull);
    await expectLater(
      opened!.customSelect('SELECT 1').get(),
      throwsA(anything),
    );
  });

  test('the services write their steps into the diagnostic log of the ports '
      '(15 16.1)', () async {
    final ports = testPorts(
      dataRoot: root,
      openDatabase: (file, keys) =>
          openLocalStore(file: file, keys: keys, inBackground: false),
    );
    final services = await InstanceServices.open(
      ports,
      InstanceInfo(
        address: Uri.parse('https://chat.example.com'),
        instanceId: '0193f2a7-0000-7000-8000-0000000000ad',
        productName: 'Team Chat',
      ),
    );
    addTearDown(services.close);
    final entries = await ports.diagnostics.entries();
    expect(
      entries.map((e) => '${e.category} ${e.code}'),
      contains('database_key db_key.created'),
    );
  });
}
