// SPDX-License-Identifier: Apache-2.0

// The file ports of a real phone build (docs/decisions.d/FIX-PHONE-SAVE-AS.md): saving and
// sharing reach the runner's dialogs, never the desktop's packages, a shared copy outlives the
// sheet only on Android, and the start deletes what an ended run left.

import 'dart:io';

import 'package:client/app/bootstrap.dart';
import 'package:client/src/generated/android_platform_api.g.dart';
import 'package:client/src/generated/ios_platform_api.g.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final messenger =
      TestWidgetsFlutterBinding.ensureInitialized().defaultBinaryMessenger;

  for (final (platform, api, codec) in [
    (AppPlatform.ios, 'IosPlatformApi', IosPlatformApi.pigeonChannelCodec),
    (
      AppPlatform.android,
      'AndroidPlatformApi',
      AndroidPlatformApi.pigeonChannelCodec,
    ),
  ]) {
    test(
      '${platform.name}: the ports show the dialogs of the runner',
      () async {
        final temporary = Directory.systemTemp.createTempSync('phone-ports');
        addTearDown(() => temporary.deleteSync(recursive: true));
        final leftovers = [
          for (final kind in ['save', 'share'])
            Directory('${temporary.path}/phone-files/$kind/old')
              ..createSync(recursive: true),
        ];
        const paths = MethodChannel('plugins.flutter.io/path_provider');
        messenger.setMockMethodCallHandler(paths, (_) async => temporary.path);
        addTearDown(() => messenger.setMockMethodCallHandler(paths, null));
        final calls = <(String, String)>[];
        for (final method in ['saveFile', 'shareFile']) {
          final channel = 'dev.flutter.pigeon.client.$api.$method';
          messenger.setMockMessageHandler(channel, (message) async {
            final [path as String] = codec.decodeMessage(message)! as List;
            calls.add((method, File(path).readAsStringSync()));
            return codec.encodeMessage(<Object?>[null]);
          });
          addTearDown(() => messenger.setMockMessageHandler(channel, null));
        }

        final files = productionPorts(platform: platform).files;
        // The folders themselves go last; before that a new copy could go with them.
        bool cleaned() => !leftovers.any((f) => f.parent.existsSync());
        for (var i = 0; i < 100 && !cleaned(); i++) {
          await Future<void>.delayed(const Duration(milliseconds: 20));
        }
        expect(cleaned(), isTrue);

        final target = (await files.picker.saveTarget('notes.txt'))!;
        File(target.path).writeAsStringSync('saved');
        expect(await target.finish(), isTrue);
        await target.dispose();
        final shared = File('${temporary.path}/notes.pdf')
          ..writeAsStringSync('shared');
        expect(await files.opener.open(shared.path), isTrue);
        expect(calls, [('saveFile', 'saved'), ('shareFile', 'shared')]);

        final copies = Directory('${temporary.path}/phone-files')
            .listSync(recursive: true)
            .whereType<File>()
            .map((f) => f.uri.pathSegments.last);
        expect(
          copies,
          platform == AppPlatform.android ? ['notes.pdf'] : isEmpty,
        );
      },
    );
  }
}
