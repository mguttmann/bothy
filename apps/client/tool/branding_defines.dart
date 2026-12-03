// SPDX-License-Identifier: Apache-2.0

/// Turns a build branding file into the inputs of a desktop build (docs/DECISIONS.md
/// D-M4-18-7, ADR 0044).
///
/// Usage, from `apps/client`:
///
/// ```sh
/// dart run tool/branding_defines.dart [--input branding.yaml] [--commit <sha>] [--check | --defaults]
/// flutter build macos --dart-define-from-file=build/branding/dart_defines.json
/// ```
///
/// The defines carry the commit the build is made from (`BRANDING_BUILD_COMMIT`: `--commit`, else
/// `git rev-parse HEAD` of the checkout, else empty; V3-88), which the app shows in About, in its
/// device entry and in its `User-Agent`. They carry no app version: the app reports the build
/// name Flutter compiles into it (`--build-name` of a release build, else `version:` of the
/// pubspec), the same name the system gets (docs/decisions.d/AUD-client-misc-01.md, ruling AUD-CM01/1).
///
/// It writes everything into `build/branding/` (ignored by git), so a build with the branding of
/// an instance leaves the tracked tree as it is (V3-87, #1272): `dart_defines.json` (read by
/// `BuildBranding.fromEnvironment`), `macos/Branding.xcconfig` (name, bundle identifier and URL
/// scheme of the macOS bundle), `ios/Branding.xcconfig` (name, bundle identifier, URL scheme and
/// signing team of the iOS app, the App Group and keychain group it shares with its extensions,
/// the simulator groups of the share device tests, M5-06, and the folder of the generated
/// entitlements), `ios/Runner/Branding.entitlements` (the associated domain for passkeys, only
/// when the branding names one, docs/decisions.d/M5-02.md D-M5-02-2; with a team the push
/// entitlement and the shared groups, M5-04), `ios/NotificationService/Branding.entitlements`
/// and `ios/ShareExtension/Branding.entitlements` (the shared groups of the extensions),
/// `windows/branding.h` (window title and URL scheme of the Windows runner) and
/// `android/branding.properties` (application ID, name, URL scheme and App Links host of the
/// Android app; docs/decisions.d/M5-03.md D-M5-03-1).
///
/// The native builds take these files when they exist: the tracked `Branding.xcconfig` of iOS and
/// macOS includes its generated twin with `#include?` (and the generated iOS one points
/// `CODE_SIGN_ENTITLEMENTS` at the generated entitlements), `windows/runner/CMakeLists.txt` puts
/// `build/branding/windows` first on the include path of `<branding.h>` (and the tracked default
/// in `windows/runner/branding_default/` after it, never next to `Runner.rc`, whose folder the
/// resource compiler searches first; docs/decisions.d/BRANDING-WIN-RC.md), and
/// `android/app/build.gradle.kts` reads the generated properties (or the file of the Gradle
/// property `brandingProperties`). Without them a build has the neutral defaults that stay
/// tracked (`macos/Runner/Configs/Branding.xcconfig`, `ios/Runner/Configs/Branding.xcconfig`, the
/// three `Branding.entitlements` of `ios/`, `windows/runner/branding_default/branding.h`,
/// `android/branding.properties`). With `--check` it writes nothing and exits with 1 when a
/// tracked default differs from what branding.example.yaml gives; `--defaults` writes the tracked
/// defaults from branding.example.yaml (and from no other file).
library;

import 'dart:convert';
import 'dart:io';

import 'package:yaml/yaml.dart';

/// The keys of a branding file this tool reads, each required.
const List<String> brandingKeys = [
  'app_name',
  'url_scheme',
  'bundle_id',
  'default_server',
];

/// The optional keys of a branding file: the public domain of the phone builds (the
/// associated domain of passkeys on iOS, the App Links host on Android), the Apple signing
/// team (both empty in a neutral build), the Android application ID (the bundle identifier
/// when absent), the update path of the build (`update_url`, an `https` address the release
/// steps of tools/distribution write from distribution.yaml; brief M7-13) and the target of
/// crash reports (`crash_dsn`, an `https` address from `crash_reports.target` of
/// distribution.yaml, the define `CRASH_DSN`; 15 16).
const List<String> optionalBrandingKeys = [
  'associated_domain',
  'development_team',
  'application_id',
  'update_url',
  'crash_dsn',
];

/// A build branding, validated.
final class Branding {
  /// Creates the branding.
  const Branding({
    required this.appName,
    required this.urlScheme,
    required this.bundleId,
    required this.defaultServer,
    this.associatedDomain = '',
    this.developmentTeam = '',
    this.updateUrl = '',
    this.crashDsn = '',
    String? applicationId,
  }) : applicationId = applicationId ?? bundleId;

  /// Parses [yamlText].
  ///
  /// Throws a [FormatException] for a missing key, an app name with characters other than
  /// letters, digits and spaces, a URL scheme that is not RFC 3986 (lower case only), a bundle
  /// identifier that is not reverse DNS, a default server that is not an `https` origin, an
  /// associated domain that is not a host name, or a signing team that is not ten upper-case
  /// letters or digits, or an application ID (given, or else the bundle identifier) that is
  /// not lower-case letters and digits in dot-separated segments that start with a letter, or
  /// an update URL or crash report target that is not an `https` address with a host.
  factory Branding.parse(String yamlText) {
    final doc = loadYaml(yamlText);
    if (doc is! YamlMap) throw const FormatException('the branding is no map');
    String value(String key) {
      final v = doc[key];
      if (v is! String || v.isEmpty) {
        throw FormatException('the branding lacks $key');
      }
      return v;
    }

    String optional(String key) {
      final v = doc[key];
      if (v == null) return '';
      if (v is! String) throw FormatException('$key: not a text');
      return v;
    }

    final branding = Branding(
      appName: value('app_name'),
      urlScheme: value('url_scheme'),
      bundleId: value('bundle_id'),
      defaultServer: value('default_server'),
      associatedDomain: optional('associated_domain'),
      developmentTeam: optional('development_team'),
      updateUrl: optional('update_url'),
      crashDsn: optional('crash_dsn'),
      applicationId: doc['application_id'] == null
          ? null
          : optional('application_id'),
    );
    if (!RegExp(r'^[A-Za-z0-9 ]+$').hasMatch(branding.appName)) {
      throw const FormatException('app_name: letters, digits and spaces only');
    }
    if (!RegExp(r'^[a-z][a-z0-9+.-]*$').hasMatch(branding.urlScheme)) {
      throw const FormatException('url_scheme: not a lower-case URI scheme');
    }
    if (!RegExp(r'^[a-z0-9-]+(\.[a-z0-9-]+)+$').hasMatch(branding.bundleId)) {
      throw const FormatException('bundle_id: not a reverse DNS name');
    }
    final server = Uri.tryParse(branding.defaultServer);
    if (server == null || server.scheme != 'https' || server.host.isEmpty) {
      throw const FormatException('default_server: not an https origin');
    }
    if (branding.associatedDomain.isNotEmpty &&
        !RegExp(r'^[a-z0-9-]+(\.[a-z0-9-]+)+$')
            .hasMatch(branding.associatedDomain)) {
      throw const FormatException('associated_domain: not a host name');
    }
    if (branding.updateUrl.isNotEmpty) {
      final update = Uri.tryParse(branding.updateUrl);
      if (update == null ||
          update.scheme != 'https' ||
          update.host.isEmpty ||
          branding.updateUrl.contains(RegExp(r'\s'))) {
        throw const FormatException('update_url: not an https address');
      }
    }
    if (branding.crashDsn.isNotEmpty) {
      final target = Uri.tryParse(branding.crashDsn);
      if (target == null ||
          target.scheme != 'https' ||
          target.host.isEmpty ||
          branding.crashDsn.contains(RegExp(r'\s'))) {
        throw const FormatException('crash_dsn: not an https address');
      }
    }
    if (branding.developmentTeam.isNotEmpty &&
        !RegExp(r'^[A-Z0-9]{10}$').hasMatch(branding.developmentTeam)) {
      throw const FormatException('development_team: not an Apple team ID');
    }
    // An Android package name that is also an RFC 3986 scheme (the OIDC redirect): no
    // hyphen, no underscore, no capital letter, no segment that starts with a digit.
    if (!RegExp(r'^[a-z][a-z0-9]*(\.[a-z][a-z0-9]*)+$')
        .hasMatch(branding.applicationId)) {
      throw const FormatException(
        'application_id: not an Android application ID; set application_id when bundle_id '
        'has a hyphen',
      );
    }
    return branding;
  }

  /// The app name the system shows (window title before discovery, bundle name).
  final String appName;

  /// The URL scheme of deep links, for example `chat-example`.
  final String urlScheme;

  /// The bundle identifier on macOS (and the package identity of M7).
  final String bundleId;

  /// The address E1 suggests.
  final String defaultServer;

  /// The domain of the `webcredentials` entitlement on iOS (passkeys, 15 8), or "".
  final String associatedDomain;

  /// The Apple team that signs the iOS app, or "" for an unsigned build.
  final String developmentTeam;

  /// The application ID of the Android app, also the scheme of its OIDC redirect.
  final String applicationId;

  /// The update path of the build (the store, TestFlight or download page, or the
  /// `.appinstaller` file), or "" in a build without one (brief M7-13).
  final String updateUrl;

  /// The target of crash reports (`CRASH_DSN`), or "" for a build that sends none.
  final String crashDsn;

  /// The JSON of `--dart-define-from-file`; `CRASH_DSN` only when the branding names a target,
  /// so a build without one can still pass `--dart-define=CRASH_DSN=<dsn>`. [commit] is the
  /// commit the build is made from (`BRANDING_BUILD_COMMIT`, V3-88), "" when unknown.
  String dartDefines({String commit = ''}) =>
      const JsonEncoder.withIndent('  ').convert({
        'BRANDING_APP_NAME': appName,
        'BRANDING_URL_SCHEME': urlScheme,
        'BRANDING_BUNDLE_ID': bundleId,
        'BRANDING_DEFAULT_SERVER': defaultServer,
        'BRANDING_ASSOCIATED_DOMAIN': associatedDomain,
        'BRANDING_APPLICATION_ID': applicationId,
        'BRANDING_UPDATE_URL': updateUrl,
        'BRANDING_BUILD_COMMIT': commit,
        if (crashDsn.isNotEmpty) 'CRASH_DSN': crashDsn,
      });

  /// The second line of every written file: generated into `build/branding/`, or the neutral
  /// default that stays tracked.
  static String _origin({required bool tracked}) => tracked
      ? 'Neutral default of branding.example.yaml (tool/branding_defines.dart --check); '
            'a build takes build/branding/ when the tool wrote it.'
      : 'Generated by tool/branding_defines.dart from the build branding; do not edit.';

  /// The macOS xcconfig that `AppInfo.xcconfig` includes; the [tracked] default ends with the
  /// optional include of the generated one, which overrides every setting.
  String xcconfig({bool tracked = false}) =>
      '// SPDX-License-Identifier: Apache-2.0\n'
      '// ${_origin(tracked: tracked)}\n'
      'BRANDING_APP_NAME = $appName\n'
      'BRANDING_BUNDLE_ID = $bundleId\n'
      'BRANDING_URL_SCHEME = $urlScheme\n'
      '${tracked ? '#include? "../../../build/branding/macos/Branding.xcconfig"\n' : ''}';

  /// The iOS xcconfig that `ios/Runner/Configs/AppInfo.xcconfig` and the extensions include. The
  /// [tracked] default ends with the optional include of the generated one; the generated one
  /// sets every setting of the default again (the simulator conditions included, so none of the
  /// default survives) and points `CODE_SIGN_ENTITLEMENTS` of every target at the generated
  /// `Branding.entitlements` through `CLIENTKIT_ENTITLEMENTS_DIR_Branding`.
  String iosXcconfig({bool tracked = false}) =>
      '// SPDX-License-Identifier: Apache-2.0\n'
      '// ${_origin(tracked: tracked)}\n'
      'BRANDING_APP_NAME = $appName\n'
      'BRANDING_BUNDLE_ID = $bundleId\n'
      'BRANDING_URL_SCHEME = $urlScheme\n'
      // No trailing space without a team: the text hooks would change the checked-in file.
      'BRANDING_DEVELOPMENT_TEAM =${_value(developmentTeam)}\n'
      // M5-04: the App Group and the keychain group the app shares with its Notification
      // Service Extension, read by both through their Info.plist; empty without a team.
      'CLIENTKIT_APP_GROUP =${_value(appGroup)}\n'
      'CLIENTKIT_KEYCHAIN_GROUP =${_value(sharedKeychainGroup)}\n'
      // M5-06: the entitlements file every iOS target signs with (`<target>/<name>.entitlements`).
      'CLIENTKIT_ENTITLEMENTS = Branding\n'
      '${developmentTeam.isEmpty ? _simulatorGroups() : _signedSimulator()}'
      '${tracked ? '#include? "../../../build/branding/ios/Branding.xcconfig"\n' : r'CLIENTKIT_ENTITLEMENTS_DIR_Branding = $(SRCROOT)/../build/branding/ios/'
                '\n'}';

  /// The simulator settings of a signed build: the same groups and entitlements as on a device.
  /// They stand here only so that the conditional settings of the tracked default, which the
  /// generated file overrides, never apply to a signed build.
  String _signedSimulator() =>
      'CLIENTKIT_APP_GROUP[sdk=iphonesimulator*] = $appGroup\n'
      'CLIENTKIT_KEYCHAIN_GROUP[sdk=iphonesimulator*] = $sharedKeychainGroup\n'
      'CLIENTKIT_ENTITLEMENTS[sdk=iphonesimulator*] = Branding\n';

  /// The groups of an unsigned simulator build for the share device tests (M5-06): with
  /// `CLIENTKIT_SIMULATOR_GROUPS=YES` in the environment of the build, a simulator build gets
  /// the App Group, the shared keychain group and the entitlements that name them, which the
  /// simulator accepts without a team signature; without the variable, and on a device, the
  /// unsigned build stays without groups (docs/decisions.d/M5-06.md).
  ///
  /// `CLIENTKIT_SIMULATOR_GROUPS=PUSH` (the mobile E2E suites, M5-11) gives the same groups and
  /// adds the push entitlement of the development environment, so the simulator registers the
  /// app for remote notifications and `xcrun simctl push` delivers to it
  /// (docs/decisions.d/M5-11.md).
  String _simulatorGroups() =>
      'CLIENTKIT_SIMULATOR_APP_GROUP_YES = group.$bundleId\n'
      'CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_YES = $bundleId.shared\n'
      'CLIENTKIT_SIMULATOR_APP_GROUP_PUSH = group.$bundleId\n'
      'CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_PUSH = $bundleId.shared\n'
      'CLIENTKIT_SIMULATOR_ENTITLEMENTS_ = Branding\n'
      'CLIENTKIT_SIMULATOR_ENTITLEMENTS_NO = Branding\n'
      'CLIENTKIT_SIMULATOR_ENTITLEMENTS_YES = SimulatorGroups\n'
      'CLIENTKIT_SIMULATOR_ENTITLEMENTS_PUSH = SimulatorPush\n'
      'CLIENTKIT_APP_GROUP[sdk=iphonesimulator*] = '
      r'$(CLIENTKIT_SIMULATOR_APP_GROUP_$(CLIENTKIT_SIMULATOR_GROUPS))'
      '\n'
      'CLIENTKIT_KEYCHAIN_GROUP[sdk=iphonesimulator*] = '
      r'$(CLIENTKIT_SIMULATOR_KEYCHAIN_GROUP_$(CLIENTKIT_SIMULATOR_GROUPS))'
      '\n'
      'CLIENTKIT_ENTITLEMENTS[sdk=iphonesimulator*] = '
      r'$(CLIENTKIT_SIMULATOR_ENTITLEMENTS_$(CLIENTKIT_SIMULATOR_GROUPS))'
      '\n';

  static String _value(String v) => v.isEmpty ? '' : ' $v';

  /// The App Group of a signed iOS build (`group.<bundle id>`), or "" without a team: App
  /// Groups and keychain sharing need a team signature (docs/decisions.d/M5-04.md D-M5-04-1).
  String get appGroup => developmentTeam.isEmpty ? '' : 'group.$bundleId';

  /// The keychain group the app shares with its extensions (`<team>.<bundle id>.shared`), or
  /// "" without a team.
  String get sharedKeychainGroup =>
      developmentTeam.isEmpty ? '' : '$developmentTeam.$bundleId.shared';

  /// The entitlements of the iOS app: the associated domain of passkeys when the branding
  /// names one, and with a team the push entitlement, the App Group and the keychain groups
  /// (the app's own group first, so its own secrets stay out of the shared one; M5-04).
  String iosEntitlements({bool tracked = false}) => _plist(
    tracked: tracked,
    (associatedDomain.isEmpty
            ? ''
            : _array('com.apple.developer.associated-domains', [
                'webcredentials:$associatedDomain',
              ])) +
        _push(appKeychainGroups: true),
  );

  /// The entitlements of the iOS Notification Service Extension and of the Share Extension:
  /// the App Group and the shared keychain group with a team, none without (M5-04, M5-06).
  String iosExtensionEntitlements({bool tracked = false}) =>
      _plist(_push(appKeychainGroups: false), tracked: tracked);

  String _push({required bool appKeychainGroups}) {
    if (developmentTeam.isEmpty) return '';
    // `development`, as Xcode writes it: a development profile grants only that value, and
    // the export for TestFlight, the App Store or ad hoc re-signs with the profile's
    // `production` (D-M5-04-10). The app reads the environment from its embedded profile.
    final aps = appKeychainGroups
        ? '\t<key>aps-environment</key>\n'
              '\t<string>development</string>\n'
        : '';
    return aps +
        _array('com.apple.security.application-groups', [appGroup]) +
        _array('keychain-access-groups', [
          if (appKeychainGroups) '$developmentTeam.$bundleId',
          sharedKeychainGroup,
        ]);
  }

  static String _array(String key, List<String> values) =>
      '\t<key>$key</key>\n'
      '\t<array>\n'
      '${values.map((v) => '\t\t<string>$v</string>\n').join()}'
      '\t</array>\n';

  static String _plist(String body, {required bool tracked}) =>
      '<?xml version="1.0" encoding="UTF-8"?>\n'
      '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
      '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
      '<!-- SPDX-License-Identifier: Apache-2.0 -->\n'
      '<!-- ${_origin(tracked: tracked)} -->\n'
      '<plist version="1.0">\n'
      '<dict>\n'
      '$body'
      '</dict>\n'
      '</plist>\n';

  /// The properties that `android/app/build.gradle.kts` reads: the application ID, the label,
  /// the URL scheme of deep links and the App Links host ("" for none, so the build declares
  /// no verified link).
  String androidProperties({bool tracked = false}) =>
      '# SPDX-License-Identifier: Apache-2.0\n'
      '# ${_origin(tracked: tracked)}\n'
      'applicationId=$applicationId\n'
      'appName=$appName\n'
      'urlScheme=$urlScheme\n'
      'appLinksHost=$associatedDomain\n';

  /// The header of the Windows runner (`#include <branding.h>`).
  String windowsHeader({bool tracked = false}) =>
      '// SPDX-License-Identifier: Apache-2.0\n'
      '// ${_origin(tracked: tracked)}\n'
      '#ifndef RUNNER_BRANDING_H_\n'
      '#define RUNNER_BRANDING_H_\n'
      '\n'
      '// The resource compiler of Runner.rc knows macros only.\n'
      '#define BRANDING_APP_NAME "$appName"  // NOSONAR\n'
      '#define BRANDING_APP_NAME_W L"$appName"\n'
      '#define BRANDING_URL_SCHEME "$urlScheme"\n'
      '#define BRANDING_URL_SCHEME_W L"$urlScheme"\n'
      '\n'
      '#endif  // RUNNER_BRANDING_H_\n';

  /// The native files of a build, by their path under `build/branding/`.
  Map<String, String> generatedFiles() => {
    'macos/Branding.xcconfig': xcconfig(),
    'ios/Branding.xcconfig': iosXcconfig(),
    'ios/Runner/Branding.entitlements': iosEntitlements(),
    'ios/NotificationService/Branding.entitlements': iosExtensionEntitlements(),
    'ios/ShareExtension/Branding.entitlements': iosExtensionEntitlements(),
    'windows/branding.h': windowsHeader(),
    'android/branding.properties': androidProperties(),
  };

  /// The tracked defaults, by their path in the app (only of branding.example.yaml).
  Map<String, String> trackedFiles() => {
    'macos/Runner/Configs/Branding.xcconfig': xcconfig(tracked: true),
    'ios/Runner/Configs/Branding.xcconfig': iosXcconfig(tracked: true),
    'ios/Runner/Branding.entitlements': iosEntitlements(tracked: true),
    'ios/NotificationService/Branding.entitlements': iosExtensionEntitlements(
      tracked: true,
    ),
    'ios/ShareExtension/Branding.entitlements': iosExtensionEntitlements(
      tracked: true,
    ),
    'windows/runner/branding_default/branding.h': windowsHeader(tracked: true),
    'android/branding.properties': androidProperties(tracked: true),
  };
}

/// The branding the tracked defaults come from.
const String exampleBranding = 'branding.example.yaml';

/// Runs the tool in [appDir]; returns the exit code. [out] receives the messages.
int run(
  List<String> args, {
  required Directory appDir,
  required StringSink out,
}) {
  var input = exampleBranding;
  var mode = '';
  String? commit;
  for (var i = 0; i < args.length; i++) {
    switch (args[i]) {
      case '--check' || '--defaults' when mode.isEmpty:
        mode = args[i];
      case '--input' when i + 1 < args.length:
        input = args[++i];
      case '--commit' when i + 1 < args.length:
        commit = args[++i];
      default:
        out.writeln(
          'usage: branding_defines.dart [--input <file>] [--commit <sha>] '
          '[--check | --defaults]',
        );
        return 2;
    }
  }
  if (mode.isNotEmpty && input != exampleBranding) {
    // The tracked files hold the neutral defaults only, never the values of an instance.
    out.writeln('branding_defines: $mode takes $exampleBranding only');
    return 2;
  }
  final Branding branding;
  try {
    branding = Branding.parse(File('${appDir.path}/$input').readAsStringSync());
  } on FormatException catch (e) {
    out.writeln('branding_defines: ${e.message}');
    return 1;
  }
  if (mode == '--check') {
    var ok = true;
    for (final MapEntry(key: path, value: text)
        in branding.trackedFiles().entries) {
      final file = File('${appDir.path}/$path');
      if (!file.existsSync() || file.readAsStringSync() != text) {
        out.writeln(
          'branding_defines: $path differs from $input '
          '(write it with --defaults)',
        );
        ok = false;
      }
    }
    return ok ? 0 : 1;
  }
  commit ??= _headCommit(appDir);
  if (commit.isNotEmpty && !RegExp(r'^[0-9a-f]{7,40}$').hasMatch(commit)) {
    out.writeln('branding_defines: --commit: not a commit ID');
    return 1;
  }
  final files = mode == '--defaults'
      ? branding.trackedFiles()
      : {
          for (final MapEntry(key: path, value: text)
              in branding.generatedFiles().entries)
            'build/branding/$path': text,
          'build/branding/dart_defines.json':
              '${branding.dartDefines(commit: commit)}\n',
        };
  for (final MapEntry(key: path, value: text) in files.entries) {
    File('${appDir.path}/$path')
      ..createSync(recursive: true)
      ..writeAsStringSync(text);
    out.writeln('wrote $path');
  }
  return 0;
}

/// The commit checked out in [appDir] (`git rev-parse HEAD`), or "" outside a git checkout (a
/// source export) or without git.
String _headCommit(Directory appDir) {
  try {
    final r = Process.runSync('git', [
      'rev-parse',
      'HEAD',
    ], workingDirectory: appDir.path);
    return r.exitCode == 0 ? (r.stdout as String).trim() : '';
  } on ProcessException {
    return '';
  }
}

void main(List<String> args) {
  exitCode = run(args, appDir: Directory.current, out: stdout);
}
