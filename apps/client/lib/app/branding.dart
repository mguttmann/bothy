// SPDX-License-Identifier: Apache-2.0

/// The build branding of the apps before the distribution of M7 (docs/DECISIONS.md
/// D-M4-18-7, docs/decisions.d/M5-02.md D-M5-02-2, ADR 0044).
library;

import 'package:flutter/services.dart' show appBuildName;

/// What the build knows about its branding: the app name the system shows, the URL scheme of
/// deep links, the bundle identifier, the Android application ID, the address E1 suggests,
/// the app version and the update path.
///
/// `tool/branding_defines.dart` writes these values from `branding.example.yaml` (or the
/// `branding.yaml` of an instance) into `--dart-define-from-file` input; a build without it
/// gets the neutral values of `branding.example.yaml`. The interface shows
/// `branding.product_name` of the instance after discovery and [appName] only where the system
/// needs a name before that (01 12, fixed requirement 20).
///
/// The app version is no value of the branding: it is the build name Flutter compiles into the
/// app (`--build-name` of a release build, else `version:` of the pubspec), the same name the
/// system gets, so the app never reports another version than its package
/// (docs/decisions.d/AUD-client-misc-01.md, ruling AUD-CM01/1).
///
/// Example: `final branding = BuildBranding.fromEnvironment;`
final class BuildBranding {
  /// Creates a branding from explicit values (tests).
  const BuildBranding({
    required this.appName,
    required this.urlScheme,
    required this.bundleId,
    required this.defaultServer,
    required this.appVersion,
    this.crashDsn = '',
    this.crashEnvironment = 'production',
    this.associatedDomain = '',
    this.updateUrl = '',
    this.buildCommit = '',
    String? applicationId,
  }) : applicationId = applicationId ?? bundleId;

  /// The branding the build was compiled with.
  static const BuildBranding fromEnvironment = BuildBranding(
    appName: String.fromEnvironment(
      'BRANDING_APP_NAME',
      defaultValue: 'ExampleChat',
    ),
    urlScheme: String.fromEnvironment(
      'BRANDING_URL_SCHEME',
      defaultValue: 'chat-example',
    ),
    bundleId: String.fromEnvironment(
      'BRANDING_BUNDLE_ID',
      defaultValue: 'com.example.chat',
    ),
    defaultServer: String.fromEnvironment(
      'BRANDING_DEFAULT_SERVER',
      defaultValue: 'https://chat.example.com',
    ),
    appVersion: appBuildName ?? '0.0.0',
    crashDsn: String.fromEnvironment('CRASH_DSN'),
    crashEnvironment: String.fromEnvironment(
      'CRASH_ENVIRONMENT',
      defaultValue: 'production',
    ),
    associatedDomain: String.fromEnvironment('BRANDING_ASSOCIATED_DOMAIN'),
    updateUrl: String.fromEnvironment('BRANDING_UPDATE_URL'),
    buildCommit: String.fromEnvironment('BRANDING_BUILD_COMMIT'),
    applicationId: String.fromEnvironment(
      'BRANDING_APPLICATION_ID',
      defaultValue: 'com.example.chat',
    ),
  );

  /// The name of the app in the system (window title before discovery).
  final String appName;

  /// The URL scheme of deep links (15 11), for example `chat-example`.
  final String urlScheme;

  /// The bundle identifier.
  final String bundleId;

  /// The application ID of the Android build (`application_id` of the branding file, else the
  /// bundle identifier); also the private-use scheme of its OIDC redirect (D-M5-03-3).
  final String applicationId;

  /// The address E1 suggests.
  final String defaultServer;

  /// The version of this build, compared with `min_client_versions` on E1: its build name
  /// (see the class), `0.0.0` for a build without one.
  final String appVersion;

  /// The crash report target of the build (the define `CRASH_DSN`), or "" for none. 15 16
  /// allows the build configuration only; there is no instance setting (docs/DECISIONS.md
  /// D-M4-31-3).
  final String crashDsn;

  /// The `environment` of every crash report (the define `CRASH_ENVIRONMENT`).
  final String crashEnvironment;

  /// The public domain of a phone build (`associated_domain` of the branding file), or ""
  /// without one: on iOS the associated domain of the `webcredentials` entitlement
  /// (D-M5-02-5), on Android the App Links host (D-M5-03-2); only with it the build offers
  /// passkeys (15 8).
  final String associatedDomain;

  /// The update path of the build (the define `BRANDING_UPDATE_URL`), or "" without one: the
  /// TestFlight or App Store page on iOS, the Play page on Android, the download address of
  /// the appcast's archives on macOS and `stable.appinstaller` on Windows, written by the
  /// release steps from `distribution.yaml` (brief M7-13; see `UpdatePath`).
  final String updateUrl;

  /// The commit the build was made from (the define `BRANDING_BUILD_COMMIT` that
  /// `tool/branding_defines.dart` writes), or "" for a build without it (V3-88, #1685).
  final String buildCommit;

  /// The version with the build state: [appVersion], and with a [buildCommit] its first twelve
  /// characters as SemVer build metadata (`0.4.0+0123456789ab`). About, the device entry
  /// (`app_version`) and the `User-Agent` show it; the version gate of E1 compares [appVersion]
  /// alone (SemVer ignores build metadata anyway).
  String get buildVersion => switch (buildCommit) {
    '' => appVersion,
    final c when c.length > 12 => '$appVersion+${c.substring(0, 12)}',
    final c => '$appVersion+$c',
  };

  /// The `User-Agent` of the app's API requests on [platform] (06 section 2 "Client
  /// identifier": `<app>/<version> (<platform>)`): [appName] with its spaces as hyphens (a
  /// product token has none) and [buildVersion].
  String userAgent(String platform) =>
      '${appName.replaceAll(' ', '-')}/$buildVersion ($platform)';

  /// Whether the build names a crash report target (15 16): only then Settings offers
  /// `privacy.crash_reports` and the crash path can start (briefs M4-25 Design note 4, M4-31).
  bool get hasCrashTarget => crashDsn.isNotEmpty;
}
