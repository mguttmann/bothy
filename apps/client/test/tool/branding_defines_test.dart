// SPDX-License-Identifier: Apache-2.0

// The build branding tool (brief M4-18 Design note 7, brief M5-02 Design note 1, brief M5-03
// Design note 1): the checked-in native files match branding.example.yaml, the defines carry
// every key, the iOS build gets its name, identifier, scheme, team and associated domain, the
// Android build its application ID, name, scheme and App Links host, a bad branding is
// refused, and the app reports the build name of its build, never a version of the branding
// (docs/decisions.d/AUD-client-misc-01.md, ruling AUD-CM01/1).

import 'dart:convert';
import 'dart:io';

import 'package:client/app/branding.dart';
import 'package:flutter/services.dart' show appBuildName;
import 'package:flutter_test/flutter_test.dart';
import 'package:yaml/yaml.dart';

import '../../tool/branding_defines.dart' as tool;

void main() {
  final app = Directory.current;

  test('the checked-in native files equal the example branding', () {
    final out = StringBuffer();
    expect(
      tool.run(['--check'], appDir: app, out: out),
      0,
      reason: '$out',
    );
  });

  test('the defaults of the build equal the example branding', () {
    final b = tool.Branding.parse(
      File('${app.path}/branding.example.yaml').readAsStringSync(),
    );
    const env = BuildBranding.fromEnvironment;
    expect(env.appName, b.appName);
    expect(env.urlScheme, b.urlScheme);
    expect(env.bundleId, b.bundleId);
    expect(env.applicationId, b.applicationId);
    expect(env.defaultServer, b.defaultServer);
    expect(Uri.parse(b.defaultServer).host, endsWith('example.com'));
  });

  test('the app reports the build name of its build', () {
    // Flutter compiles the build name into the Dart code (`--build-name` of a release build,
    // else `version:` of the pubspec) and hands the same name to the system, so the version
    // the app reports is the version of its package. A test build has no `--build-name`.
    const env = BuildBranding.fromEnvironment;
    expect(env.appVersion, appBuildName);
    final pubspec = loadYaml(
      File('${app.path}/pubspec.yaml').readAsStringSync(),
    ) as YamlMap;
    expect(env.appVersion, (pubspec['version'] as String).split('+').first);
  });

  test('a run writes the defines and the native files', () async {
    final dir = await Directory.systemTemp.createTemp('branding');
    addTearDown(() => dir.delete(recursive: true));
    // No pubspec in the folder: the tool reads no version, the build name is Flutter's.
    File('${dir.path}/b.yaml').writeAsStringSync(
      'app_name: Team Chat\nurl_scheme: team-chat\nbundle_id: com.example.team\n'
      'default_server: https://team.example.com\n',
    );
    final out = StringBuffer();
    expect(
      tool.run(
        ['--input', 'b.yaml', '--commit', '0123456789abcdef0123'],
        appDir: dir,
        out: out,
      ),
      0,
    );
    final defines = jsonDecode(
      File('${dir.path}/build/branding/dart_defines.json').readAsStringSync(),
    ) as Map<String, Object?>;
    expect(defines, {
      'BRANDING_APP_NAME': 'Team Chat',
      'BRANDING_URL_SCHEME': 'team-chat',
      'BRANDING_BUNDLE_ID': 'com.example.team',
      'BRANDING_DEFAULT_SERVER': 'https://team.example.com',
      'BRANDING_ASSOCIATED_DOMAIN': '',
      'BRANDING_APPLICATION_ID': 'com.example.team',
      'BRANDING_UPDATE_URL': '',
      // V3-88: the commit of the build.
      'BRANDING_BUILD_COMMIT': '0123456789abcdef0123',
    });
    expect(
      tool.run(
        ['--input', 'b.yaml', '--commit', 'main'],
        appDir: dir,
        out: out,
      ),
      1,
      reason: 'a branch name is no commit ID',
    );
    expect(
      File('${dir.path}/build/branding/macos/Branding.xcconfig')
          .readAsStringSync(),
      contains('BRANDING_URL_SCHEME = team-chat'),
    );
    expect(
      File('${dir.path}/build/branding/windows/branding.h').readAsStringSync(),
      allOf(
        contains('#define BRANDING_APP_NAME_W L"Team Chat"'),
        contains('#define BRANDING_APP_NAME "Team Chat"'),
      ),
    );
    // V3-87: nothing outside build/branding/ is written for a branding of its own.
    expect(
      dir
          .listSync(recursive: true)
          .whereType<File>()
          .map((f) => f.path.substring(dir.path.length + 1))
          .where((p) => !p.startsWith('build/branding/')),
      ['b.yaml'],
    );
    // --check and --defaults hold the tracked defaults of branding.example.yaml only.
    expect(
      tool.run(['--input', 'b.yaml', '--check'], appDir: dir, out: out),
      2,
    );
    expect(
      tool.run(['--input', 'b.yaml', '--defaults'], appDir: dir, out: out),
      2,
    );
    expect(tool.run(['--check', '--defaults'], appDir: dir, out: out), 2);
    expect(tool.run(['--bogus'], appDir: dir, out: out), 2);
  });

  test(
    'the version resource of client.exe names the branding and the license',
    () {
      // No template values of `flutter create`: the name comes from branding.h, the copyright
      // line names the license as the macOS runner does.
      final rc = File('${app.path}/windows/runner/Runner.rc')
          .readAsStringSync();
      expect(rc, contains('#include <branding.h>'));
      expect(rc, isNot(contains('com.example')));
      expect(rc, isNot(contains('All rights reserved')));
      for (final key in ['CompanyName', 'FileDescription', 'ProductName']) {
        expect(
          rc,
          contains('VALUE "$key", BRANDING_APP_NAME "\\0"'),
          reason: key,
        );
      }
      expect(
        rc,
        contains(
          'VALUE "LegalCopyright", "Licensed under the Apache License, Version 2.0." "\\0"',
        ),
      );
    },
  );

  test('the iOS build gets name, identifier, scheme, team and domain', () async {
    final dir = await Directory.systemTemp.createTemp('branding');
    addTearDown(() => dir.delete(recursive: true));
    const base =
        'app_name: Team Chat\nurl_scheme: team-chat\nbundle_id: com.example.team\n'
        'default_server: https://team.example.com\n';
    File('${dir.path}/b.yaml').writeAsStringSync(
      '${base}associated_domain: team.example.com\ndevelopment_team: ABCDE12345\n',
    );
    File('${dir.path}/plain.yaml').writeAsStringSync(base);
    final out = StringBuffer();
    expect(tool.run(['--input', 'b.yaml'], appDir: dir, out: out), 0);
    final xcconfig = File('${dir.path}/build/branding/ios/Branding.xcconfig')
        .readAsStringSync();
    expect(xcconfig, contains('BRANDING_APP_NAME = Team Chat'));
    expect(xcconfig, contains('BRANDING_BUNDLE_ID = com.example.team'));
    expect(xcconfig, contains('BRANDING_URL_SCHEME = team-chat'));
    expect(xcconfig, contains('BRANDING_DEVELOPMENT_TEAM = ABCDE12345'));
    final entitlements = File(
      '${dir.path}/build/branding/ios/Runner/Branding.entitlements',
    ).readAsStringSync();
    expect(entitlements, contains('com.apple.developer.associated-domains'));
    expect(
      entitlements,
      contains('<string>webcredentials:team.example.com</string>'),
    );
    // M5-04: a signed build shares an App Group and a keychain group with its Notification
    // Service Extension and receives pushes; the extension gets the same groups.
    expect(xcconfig, contains('CLIENTKIT_APP_GROUP = group.com.example.team'));
    expect(
      xcconfig,
      contains('CLIENTKIT_KEYCHAIN_GROUP = ABCDE12345.com.example.team.shared'),
    );
    for (final file in [
      'ios/Runner/Branding.entitlements',
      'ios/NotificationService/Branding.entitlements',
      'ios/ShareExtension/Branding.entitlements',
    ]) {
      final text = File('${dir.path}/build/branding/$file').readAsStringSync();
      expect(text, contains('<string>group.com.example.team</string>'));
      expect(
        text,
        contains('<string>ABCDE12345.com.example.team.shared</string>'),
      );
    }
    expect(entitlements, contains('<key>aps-environment</key>'));
    // M5-06: a signed build signs every target with its branding entitlements, also on the
    // simulator, so it never needs the simulator groups.
    expect(xcconfig, contains('CLIENTKIT_ENTITLEMENTS = Branding\n'));
    expect(xcconfig, isNot(contains('CLIENTKIT_SIMULATOR')));
    // V3-87: the conditions of the tracked default never reach a signed build.
    expect(
      xcconfig,
      allOf(
        contains(
          'CLIENTKIT_APP_GROUP[sdk=iphonesimulator*] = group.com.example.team\n',
        ),
        contains(
          'CLIENTKIT_KEYCHAIN_GROUP[sdk=iphonesimulator*] = '
          'ABCDE12345.com.example.team.shared\n',
        ),
        contains('CLIENTKIT_ENTITLEMENTS[sdk=iphonesimulator*] = Branding\n'),
      ),
    );
    expect(
      entitlements,
      contains('<string>ABCDE12345.com.example.team</string>'),
      reason: 'the app keeps its own default keychain group first',
    );
    final defines = jsonDecode(
      File('${dir.path}/build/branding/dart_defines.json').readAsStringSync(),
    ) as Map<String, Object?>;
    expect(defines['BRANDING_ASSOCIATED_DOMAIN'], 'team.example.com');

    // Without a domain the build has no associated domain entitlement and no passkeys
    // (15 8; D-M5-02-5); without a team the build is unsigned.
    expect(tool.run(['--input', 'plain.yaml'], appDir: dir, out: out), 0);
    expect(
      File('${dir.path}/build/branding/ios/Runner/Branding.entitlements')
          .readAsStringSync(),
      isNot(contains('associated-domains')),
    );
    expect(
      File('${dir.path}/build/branding/ios/Branding.xcconfig')
          .readAsStringSync(),
      contains('BRANDING_DEVELOPMENT_TEAM =\n'),
    );
    // Without a team there is no App Group, no keychain group and no push.
    expect(
      File('${dir.path}/build/branding/ios/Branding.xcconfig')
          .readAsStringSync(),
      allOf(
        contains('CLIENTKIT_APP_GROUP =\n'),
        contains('CLIENTKIT_KEYCHAIN_GROUP =\n'),
      ),
    );
    for (final file in [
      'ios/NotificationService/Branding.entitlements',
      'ios/ShareExtension/Branding.entitlements',
    ]) {
      expect(
        File('${dir.path}/build/branding/$file').readAsStringSync(),
        allOf(
          isNot(contains('application-groups')),
          isNot(contains('aps-environment')),
        ),
      );
    }
    // M5-06: an unsigned simulator build gets the groups only when the share device tests ask
    // for them with CLIENTKIT_SIMULATOR_GROUPS=YES in the environment; the simulator checks no
    // signature, a device build stays without groups.
    final unsigned = File('${dir.path}/build/branding/ios/Branding.xcconfig')
        .readAsStringSync();
    for (final line in [
      'CLIENTKIT_ENTITLEMENTS = Branding\n',
      'CLIENTKIT_APP_GROUP[sdk=iphonesimulator*] = '
          r'$(CLIENTKIT_SIMULATOR_APP_GROUP_$(CLIENTKIT_SIMULATOR_GROUPS))',
      'CLIENTKIT_KEYCHAIN_GROUP[sdk=iphonesimulator*] = '
          r'$(CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_$(CLIENTKIT_SIMULATOR_GROUPS))',
      'CLIENTKIT_ENTITLEMENTS[sdk=iphonesimulator*] = '
          r'$(CLIENTKIT_SIMULATOR_ENTITLEMENTS_$(CLIENTKIT_SIMULATOR_GROUPS))',
      'CLIENTKIT_SIMULATOR_APP_GROUP_YES = group.com.example.team\n',
      'CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_YES = com.example.team.shared\n',
      'CLIENTKIT_SIMULATOR_ENTITLEMENTS_YES = SimulatorGroups\n',
      'CLIENTKIT_SIMULATOR_ENTITLEMENTS_ = Branding\n',
      // M5-11: CLIENTKIT_SIMULATOR_GROUPS=PUSH adds the push entitlement to the same groups, so
      // the simulator registers the app for remote notifications and `xcrun simctl push`
      // delivers to it (the mobile E2E suites).
      'CLIENTKIT_SIMULATOR_APP_GROUP_PUSH = group.com.example.team\n',
      'CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_PUSH = com.example.team.shared\n',
      'CLIENTKIT_SIMULATOR_ENTITLEMENTS_PUSH = SimulatorPush\n',
    ]) {
      expect(unsigned, contains(line));
    }
  });

  test('the Android build gets application ID, name, scheme and App Links host', () async {
    final dir = await Directory.systemTemp.createTemp('branding');
    addTearDown(() => dir.delete(recursive: true));
    const base =
        'app_name: Team Chat\nurl_scheme: team-chat\nbundle_id: com.example.team-chat\n'
        'default_server: https://team.example.com\napplication_id: com.example.teamchat\n';
    File('${dir.path}/b.yaml')
        .writeAsStringSync('${base}associated_domain: team.example.com\n');
    File('${dir.path}/plain.yaml').writeAsStringSync(base);
    final out = StringBuffer();
    expect(tool.run(['--input', 'b.yaml'], appDir: dir, out: out), 0);
    String properties() =>
        File('${dir.path}/build/branding/android/branding.properties')
            .readAsStringSync();
    expect(properties(), contains('applicationId=com.example.teamchat\n'));
    expect(properties(), contains('appName=Team Chat\n'));
    expect(properties(), contains('urlScheme=team-chat\n'));
    expect(properties(), contains('appLinksHost=team.example.com\n'));
    final defines = jsonDecode(
      File('${dir.path}/build/branding/dart_defines.json').readAsStringSync(),
    ) as Map<String, Object?>;
    expect(defines['BRANDING_APPLICATION_ID'], 'com.example.teamchat');
    expect(defines['BRANDING_BUNDLE_ID'], 'com.example.team-chat');

    // Without a public domain the build has no App Links (D-M5-03-2).
    expect(tool.run(['--input', 'plain.yaml'], appDir: dir, out: out), 0);
    expect(properties(), contains('appLinksHost=\n'));
  });

  test('the update path of a release reaches the defines (M7-13)', () {
    final b = tool.Branding.parse(
      'app_name: A\nurl_scheme: a-b\nbundle_id: com.example.a\n'
      'default_server: https://a.example.com\n'
      'update_url: https://apps.example.com/a\n',
    );
    expect(b.updateUrl, 'https://apps.example.com/a');
    expect(
      (jsonDecode(b.dartDefines()) as Map)['BRANDING_UPDATE_URL'],
      'https://apps.example.com/a',
    );
    expect(BuildBranding.fromEnvironment.updateUrl, isEmpty);
  });

  test('the crash report target of a release reaches the defines', () {
    final b = tool.Branding.parse(
      'app_name: A\nurl_scheme: a-b\nbundle_id: com.example.a\n'
      'default_server: https://a.example.com\n'
      'crash_dsn: https://key@crash.example.com/1\n',
    );
    expect(b.crashDsn, 'https://key@crash.example.com/1');
    expect(
      (jsonDecode(b.dartDefines()) as Map)['CRASH_DSN'],
      'https://key@crash.example.com/1',
    );
  });

  test('a bad branding is refused with its reason', () {
    String? reason(String yaml) {
      try {
        tool.Branding.parse(yaml);
        return null;
      } on FormatException catch (e) {
        return e.message;
      }
    }

    const ok =
        'app_name: A\nurl_scheme: a-b\nbundle_id: com.example.a\n'
        'default_server: https://a.example.com\n';
    expect(reason(ok), isNull);
    expect(reason('x'), contains('no map'));
    expect(reason('app_name: A\n'), contains('url_scheme'));
    expect(reason(ok.replaceFirst('A\n', 'A"; rm\n')), contains('app_name'));
    expect(reason(ok.replaceFirst('a-b', 'A_B')), contains('url_scheme'));
    expect(
      reason(ok.replaceFirst('com.example.a', 'nodots')),
      contains('bundle_id'),
    );
    expect(
      reason(ok.replaceFirst('https://a', 'http://a')),
      contains('default_server'),
    );
    expect(
      reason('${ok}associated_domain: https://a.example.com\n'),
      contains('associated_domain'),
    );
    expect(
      reason('${ok}development_team: abc\n'),
      contains('development_team'),
    );
    expect(
      reason('${ok}update_url: http://apps.example.com/a\n'),
      contains('update_url'),
    );
    expect(
      reason('${ok}crash_dsn: http://key@crash.example.com/1\n'),
      contains('crash_dsn'),
    );
    // The application ID is also the scheme of the OIDC redirect: lower-case letters and
    // digits per segment; a bundle identifier with a hyphen needs its own application_id.
    expect(
      reason(ok.replaceFirst('com.example.a', 'com.example.a-b')),
      contains('application_id'),
    );
    expect(
      reason('${ok}application_id: com.example.A\n'),
      contains('application_id'),
    );
    expect(
      reason('${ok}application_id: com.1example\n'),
      contains('application_id'),
    );
    expect(reason('${ok}application_id: com.example.ab\n'), isNull);
  });

  test(
    'a build with the branding of an instance leaves git status clean',
    () async {
      // V3-87 (#1272): a copy of the app's tracked native files in a repository of its own with
      // the ignore rules of this repository; the tool runs with an instance branding.
      final dir = await Directory.systemTemp.createTemp('branding');
      addTearDown(() => dir.delete(recursive: true));
      final copy = Directory('${dir.path}/apps/client')
        ..createSync(recursive: true);
      final example = tool.Branding.parse(
        File('${app.path}/$exampleFile').readAsStringSync(),
      );
      for (final path in [exampleFile, ...example.trackedFiles().keys]) {
        File('${copy.path}/$path')
          ..createSync(recursive: true)
          ..writeAsBytesSync(File('${app.path}/$path').readAsBytesSync());
      }
      File('${dir.path}/.gitignore').writeAsBytesSync(
        File('${app.path}/../../.gitignore').readAsBytesSync(),
      );
      File('${copy.path}/instance.yaml').writeAsStringSync(
        'app_name: Team Chat\nurl_scheme: team-chat\nbundle_id: com.example.team\n'
        'default_server: https://team.example.com\n'
        'associated_domain: team.example.com\ndevelopment_team: ABCDE12345\n',
      );
      String git(List<String> args) {
        final r = Process.runSync('git', [
          '-c',
          'user.name=Alex',
          '-c',
          'user.email=alex@example.com',
          ...args,
        ], workingDirectory: dir.path);
        expect(r.exitCode, 0, reason: '${r.stderr}');
        return r.stdout as String;
      }

      git(['init', '-q']);
      git(['add', '-A']);
      git(['commit', '-q', '-m', 'tracked']);
      final out = StringBuffer();
      expect(
        tool.run(['--input', 'instance.yaml'], appDir: copy, out: out),
        0,
        reason: '$out',
      );
      expect(git(['status', '--porcelain', '--untracked-files=all']), isEmpty);
      // V3-88: without --commit the defines carry the commit checked out.
      expect(
        (jsonDecode(
          File('${copy.path}/build/branding/dart_defines.json')
              .readAsStringSync(),
        ) as Map)['BRANDING_BUILD_COMMIT'],
        git(['rev-parse', 'HEAD']).trim(),
      );
      expect(
        File('${copy.path}/build/branding/ios/Branding.xcconfig')
            .readAsStringSync(),
        contains('BRANDING_DEVELOPMENT_TEAM = ABCDE12345'),
      );
      expect(
        tool.run(['--check'], appDir: copy, out: out),
        0,
        reason: '$out',
      );
    },
  );

  test('the generated iOS xcconfig sets every setting of the tracked default again', () {
    // The tracked default includes the generated file last; a setting the generated file left
    // out (a simulator condition, for example) would keep the neutral value.
    Set<String> keys(String xcconfig) => {
      for (final line in xcconfig.split('\n'))
        if (line.contains(' =') && !line.startsWith('//'))
          line.substring(0, line.indexOf(' =')),
    };
    final tracked = keys(
      tool.Branding.parse(File('${app.path}/$exampleFile').readAsStringSync())
          .iosXcconfig(tracked: true),
    );
    const base =
        'app_name: A\nurl_scheme: a-b\nbundle_id: com.example.a\n'
        'default_server: https://a.example.com\n';
    for (final yaml in [base, '${base}development_team: ABCDE12345\n']) {
      final generated = keys(tool.Branding.parse(yaml).iosXcconfig());
      expect(
        generated.containsAll(tracked.difference(_unsignedOnly)),
        isTrue,
        reason: '${tracked.difference(generated)}',
      );
      expect(generated, contains('CLIENTKIT_ENTITLEMENTS_DIR_Branding'));
    }
  });

  test('every reader of the native branding takes build/branding/ first', () {
    // V3-87: a script or release step that read only a tracked default would see the neutral
    // values in a build with the branding of an instance. Each file that names a native branding
    // file also names the folder (a line-level check is the business of each reader's own test,
    // as tools/distribution/tests/test_ios.py for the release entitlements).
    final readers = [
      for (final dir in [
        '${app.path}/tool',
        '${app.path}/../../tools/distribution',
      ])
        for (final f in Directory(dir).listSync().whereType<File>())
          if (f.path.endsWith('.sh') || f.path.endsWith('.py')) f,
    ];
    final names = RegExp(
      r'branding\.properties|Branding\.xcconfig|Branding\.entitlements|branding\.h\b',
    );
    var checked = 0;
    for (final f in readers) {
      final text = f.readAsStringSync();
      if (!names.hasMatch(text)) continue;
      checked++;
      expect(text, contains('build/branding'), reason: f.path);
    }
    expect(checked, greaterThan(4));
  });

  test(
    'the native builds take build/branding/ before the tracked defaults',
    () {
      final b = tool.Branding.parse(
        File('${app.path}/$exampleFile').readAsStringSync(),
      );
      String read(String path) => File('${app.path}/$path').readAsStringSync();
      // xcconfig: `#include?` is relative to the including file.
      for (final (tracked, generated) in [
        ('macos/Runner/Configs/Branding.xcconfig', 'macos/Branding.xcconfig'),
        ('ios/Runner/Configs/Branding.xcconfig', 'ios/Branding.xcconfig'),
      ]) {
        final include = RegExp(
          r'^#include\? "([^"]+)"$',
          multiLine: true,
        ).firstMatch(read(tracked))!.group(1)!;
        expect(
          Uri.file(tracked).resolve(include).toFilePath(),
          'build/branding/$generated',
        );
        expect(b.generatedFiles(), contains(generated));
      }
      // Entitlements: every target signs with the generated file of its folder when the generated
      // xcconfig names the folder (relative to SRCROOT, the ios folder).
      final dirLine = RegExp(
        r'^CLIENTKIT_ENTITLEMENTS_DIR_Branding = \$\(SRCROOT\)/(.+)$',
        multiLine: true,
      ).firstMatch(b.iosXcconfig())!.group(1)!;
      expect(
        Uri.file('ios/').resolve(dirLine).toFilePath(),
        'build/branding/ios/',
      );
      const dir = r'$(CLIENTKIT_ENTITLEMENTS_DIR_$(CLIENTKIT_ENTITLEMENTS))';
      final settings = [
        ...RegExp(r'CODE_SIGN_ENTITLEMENTS = "?([^";\n]+)')
            .allMatches(read('ios/Runner.xcodeproj/project.pbxproj')),
        ...RegExp(r'CODE_SIGN_ENTITLEMENTS = (.+)').allMatches(
          read('ios/NotificationService/NotificationService.xcconfig') +
              read('ios/ShareExtension/ShareExtension.xcconfig'),
        ),
      ].map((m) => m.group(1)!).toList();
      expect(settings, hasLength(5));
      for (final setting in settings) {
        expect(setting, startsWith(dir));
        final target = setting
            .substring(dir.length)
            .replaceFirst(r'$(CLIENTKIT_ENTITLEMENTS)', 'Branding');
        expect(b.generatedFiles(), contains('ios/$target'));
        expect(File('${app.path}/ios/$target').existsSync(), isTrue);
      }
      // Windows: the generated folder comes first on the include path of <branding.h>.
      final cmake = read('windows/runner/CMakeLists.txt');
      expect(
        cmake,
        contains(
          'target_include_directories(\${BINARY_NAME} BEFORE PRIVATE\n'
          '  "\${CMAKE_CURRENT_SOURCE_DIR}/../../build/branding/windows")',
        ),
      );
      for (final source in ['main.cpp', 'deep_link.cpp', 'Runner.rc']) {
        final text = read('windows/runner/$source');
        expect(text, contains('#include <branding.h>'), reason: source);
        expect(text, isNot(contains('#include "branding.h"')), reason: source);
      }
      // Windows: no header of that name where the resource compiler looks before its include
      // path (BRANDING-WIN-RC/1).
      _expectWindowsBrandingOrder(app, b);
      // Android: the generated properties before the tracked default.
      expect(
        read('android/app/build.gradle.kts'),
        contains(
          'rootProject.file("../build/branding/android/branding.properties")',
        ),
      );
    },
  );
}

/// Holds the order in which the Windows build finds `<branding.h>` (BRANDING-WIN-RC/1).
///
/// rc.exe searches the current directory before its `/I` directories, and on a Windows 11 build
/// it took the header next to Runner.rc although CMake put the generated folder first. So no
/// folder of an `.rc` file of the runner may hold a `branding.h`, the include path of the runner
/// starts with `build/branding/windows`, and the tracked default is reachable only through a
/// later entry of that path.
void _expectWindowsBrandingOrder(Directory app, tool.Branding b) {
  final windows = Directory('${app.path}/windows');
  String rel(String path) => path.substring(app.path.length + 1);
  final rcFolders = {
    for (final f in windows.listSync(recursive: true).whereType<File>())
      if (f.path.toLowerCase().endsWith('.rc')) f.parent.path,
  };
  expect(rcFolders, isNotEmpty);
  // windows/ is CMAKE_SOURCE_DIR, also an include directory of the runner.
  for (final folder in {...rcFolders, windows.path}) {
    expect(
      File('$folder/branding.h').existsSync(),
      isFalse,
      reason: '${rel(folder)} holds a branding.h that rc.exe finds first',
    );
  }
  // The effective include path of the runner: BEFORE entries go to the front in their order.
  final cmake = File('${app.path}/windows/runner/CMakeLists.txt')
      .readAsStringSync();
  final before = <String>[];
  final after = <String>[];
  for (final m in RegExp(
    r'target_include_directories\(\$\{BINARY_NAME\}((?:\s+BEFORE)?)\s+PRIVATE\s+"([^"]+)"\)',
  ).allMatches(cmake)) {
    final dir = Uri.file('windows/runner/x')
        .resolve(
          m
              .group(2)!
              .replaceAll(r'${CMAKE_CURRENT_SOURCE_DIR}', '.')
              .replaceAll(r'${CMAKE_SOURCE_DIR}', '..'),
        )
        .toFilePath();
    (m.group(1)!.isEmpty ? after : before).add(
      dir.replaceAll(RegExp(r'/$'), ''),
    );
  }
  final path = [...before.reversed, ...after];
  expect(path.first, 'build/branding/windows');
  expect(b.generatedFiles(), contains('windows/branding.h'));
  final tracked = b.trackedFiles().keys.where((p) => p.endsWith('branding.h'));
  expect(tracked, hasLength(1));
  final holders = [
    for (final dir in path.skip(1))
      if (File('${app.path}/$dir/branding.h').existsSync()) '$dir/branding.h',
  ];
  expect(holders, [tracked.single]);
}

/// The settings of the tracked iOS default that only an unsigned build has.
const Set<String> _unsignedOnly = {
  'CLIENTKIT_SIMULATOR_APP_GROUP_YES',
  'CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_YES',
  'CLIENTKIT_SIMULATOR_APP_GROUP_PUSH',
  'CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_PUSH',
  'CLIENTKIT_SIMULATOR_ENTITLEMENTS_',
  'CLIENTKIT_SIMULATOR_ENTITLEMENTS_NO',
  'CLIENTKIT_SIMULATOR_ENTITLEMENTS_YES',
  'CLIENTKIT_SIMULATOR_ENTITLEMENTS_PUSH',
};

/// The branding of the tracked defaults.
const String exampleFile = tool.exampleBranding;
