// SPDX-License-Identifier: Apache-2.0

// The category colors come from the generated table of `color.category.*` (`DsColors.category`,
// tools/design-tokens/tokenkit/emit_dart.py); these tests hold the hand-written enum
// DsCategory and the avatar tiles to that table (design-system-18), so a new category in the
// tokens fails here until the enum and the tiles know it.

import 'package:design_system/design_system.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('DsCategory names exactly the generated category keys', () {
    expect(
      DsCategory.values.map((c) => c.code).toSet(),
      DsColors.categoryKeys.toSet(),
    );
  });

  test('every category has its roles in both themes', () {
    for (final colors in [DsColors.light, DsColors.dark]) {
      for (final key in DsColors.categoryKeys) {
        expect(colors.category(key), isNotNull, reason: key);
      }
      expect(colors.category('no-such-category'), isNull);
    }
    final spruce = DsColors.light.category('spruce')!;
    expect(spruce.chipBg, DsColors.light.categorySpruceChipBg);
    expect(spruce.onSidebar, DsColors.light.categorySpruceOnSidebar);
  });

  test(
    'the avatar tiles are six distinct categories, a team member all eight',
    () {
      expect(DsAvatar.tiles, hasLength(6));
      expect(DsAvatar.tiles.toSet(), hasLength(6));
      expect(DsAvatar.teamTiles.take(6), DsAvatar.tiles);
      expect(DsAvatar.teamTiles.toSet(), DsCategory.values.toSet());
      expect(DsAvatar.teamTiles, hasLength(DsCategory.values.length));
    },
  );

  testWidgets('chip and sidebar colors are the category tokens', (
    tester,
  ) async {
    late BuildContext ctx;
    await tester.pumpWidget(
      MaterialApp(
        theme: buildDsTheme(
          const DsContext(
            theme: DsThemeMode.dark,
            density: DsDensityMode.comfortable,
            motion: DsMotionMode.full,
            accent: 'spruce',
          ),
        ),
        home: Builder(
          builder: (context) {
            ctx = context;
            return const SizedBox();
          },
        ),
      ),
    );
    const c = DsColors.dark;
    expect(dsCategoryChip(ctx, DsCategory.moss), (
      bg: c.categoryMossChipBg,
      fg: c.categoryMossChipFg,
    ));
    expect(
      dsCategoryOnSidebar(ctx, DsCategory.granite),
      c.categoryGraniteOnSidebar,
    );
  });
}
