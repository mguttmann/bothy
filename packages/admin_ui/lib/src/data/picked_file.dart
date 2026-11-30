// SPDX-License-Identifier: Apache-2.0

/// A file the person picked in the host's file dialog: the manifest of the install and update
/// flows (11 4.1), the logo of the branding and the archive of an import. It lives in the data
/// layer because the repositories send it; the dialog itself is the host's (`ManifestPicker`).
library;

import 'dart:typed_data';

/// A file the person picked: its name and its bytes.
final class PickedFile {
  /// Creates the file.
  const PickedFile(this.name, this.bytes);

  /// The file name, for example `repo-bridge.yaml`; the flows read a `.yaml` or `.yml` name as
  /// YAML.
  final String name;

  /// The content.
  final Uint8List bytes;
}
