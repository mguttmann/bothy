// SPDX-License-Identifier: Apache-2.0

/// The manifest selection step shared by the install and the update of an app: read the picked
/// file, have the server validate it and show what failed (11 4.1, 4.2; audit finding
/// admin-ui-agents-apps-hosts-17: the step was written twice).
library;

import 'package:api_client/api_client.dart' show ProblemFieldError;
import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import '../data/admin_repository.dart';
import '../data/apps_repository.dart';
import 'app_labels.dart';
import 'manifest_picker.dart';

/// What the step found for one picked file: exactly one of [upload] (valid), [fileProblem]
/// (unreadable, nothing was sent) and [errors] (the server's failed rules).
final class ManifestStepResult {
  const ManifestStepResult._({this.upload, this.fileProblem, this.errors});

  /// The valid manifest, or null.
  final ManifestUpload? upload;

  /// Why the file could not be read, or null.
  final ManifestFileProblem? fileProblem;

  /// The rules the server refused, or null.
  final List<ProblemFieldError>? errors;
}

/// Reads [file] and, when it parses, validates it with `validateManifest` (nothing is stored).
/// A failed call (no answer, `403`) is thrown for the dialog's own failure text.
///
/// Example: `final r = await checkPickedManifest(repository, file);`
Future<ManifestStepResult> checkPickedManifest(
  AdminRepository repository,
  PickedFile file,
) async {
  final ManifestUpload upload;
  try {
    upload = ManifestUpload.read(file.name, file.bytes);
  } on ManifestFileError catch (e) {
    return ManifestStepResult._(fileProblem: e.problem);
  }
  final check = await repository.validateManifest(upload);
  return check.valid
      ? ManifestStepResult._(upload: upload)
      : ManifestStepResult._(errors: check.errors);
}

/// The problems of the step: the file problem as a banner (`<keyPrefix>.fileError`) and the
/// failed rules as a list with pointer, code and the server's English detail
/// (`<keyPrefix>.errors`). Nothing when both are null.
///
/// Example: `ManifestStepProblems(keyPrefix: 'update', fileProblem: p, errors: e)`.
class ManifestStepProblems extends StatelessWidget {
  /// Creates the view.
  const ManifestStepProblems({
    super.key,
    required this.keyPrefix,
    this.fileProblem,
    this.errors,
  });

  /// The prefix of the keys, for example `install`.
  final String keyPrefix;

  /// Why the file could not be read, or null.
  final ManifestFileProblem? fileProblem;

  /// The rules the server refused, or null.
  final List<ProblemFieldError>? errors;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final danger = dsToneColors(context, DsTone.danger);
    final dangerText = dsTextStyle(DsType.bodySm).copyWith(color: danger.fg);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (fileProblem case final problem?) ...[
          const SizedBox(height: DsSpace.s8),
          DsBanner(
            key: ValueKey('$keyPrefix.fileError'),
            tone: DsTone.danger,
            text: manifestFileProblemText(l, problem),
          ),
        ],
        if (errors case final errors?) ...[
          const SizedBox(height: DsSpace.s8),
          Container(
            key: ValueKey('$keyPrefix.errors'),
            padding: const EdgeInsets.all(DsSpace.s8),
            decoration: BoxDecoration(
              color: danger.subtle,
              border: Border.all(
                color: danger.border,
                width: DsBorderWidth.hairline,
              ),
              borderRadius: BorderRadius.circular(DsRadius.md),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  l.adminAppInvalid,
                  style: dsTextStyle(DsType.bodyStrong)
                      .copyWith(color: danger.fg),
                ),
                for (final e in errors) ...[
                  const SizedBox(height: DsSpace.s4),
                  Text(
                    l.adminAppErrorLine(
                      e.pointer.isEmpty ? l.adminAppManifestRoot : e.pointer,
                      e.code,
                    ),
                    style: dangerText,
                  ),
                  // The server's short English detail, unchanged (D-M2-24-3).
                  if (e.detail case final detail? when detail.isNotEmpty)
                    Text(detail, locale: const Locale('en'), style: dangerText),
                ],
              ],
            ),
          ),
        ],
      ],
    );
  }
}
