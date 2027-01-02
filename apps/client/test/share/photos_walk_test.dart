// SPDX-License-Identifier: Apache-2.0

// The decisions of the walk through Photos in the iOS share device tests
// (integration_test/share/support/photos_walk.dart), without a simulator.

import 'dart:ui' show Rect;

import 'package:flutter_test/flutter_test.dart';

import '../../integration_test/share/support/photos_walk.dart';

void main() {
  test('the walk acts after five idle rounds (PL/58)', () {
    expect(PhotosWalk().idleRounds, 5);
  });

  test('a photo is tapped when two rounds see it at the same place', () {
    final walk = PhotosWalk();
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.8))), isEmpty);
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.7))), isEmpty);
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.7))), [
      PhotosStep.tapPhoto,
    ]);
    expect(walk.next(const PhotosView(share: Offset(0.1, 0.9))), [
      PhotosStep.tapShare,
    ]);
    expect(walk.described, 'photo x1');
  });

  test(
    'the walk scrolls to a newest photo off screen and down to the grid',
    () {
      final walk = PhotosWalk();
      expect(
        walk.next(const PhotosView(libraryAbove: true, headerClose: true)),
        [PhotosStep.closeHeader, PhotosStep.swipeDown],
      );
      expect(walk.next(const PhotosView(newestExists: true)), [
        PhotosStep.swipeUp,
      ]);
      expect(walk.next(const PhotosView(headerClose: true, libraryTab: true)), [
        PhotosStep.libraryTab,
      ]);
      expect(walk.described, 'swipe down x1, swipe up x1, LibraryTab x1');
    },
  );

  // Main run 40671022325: after the welcome sheet Photos showed the grid's frame without any
  // photo in the accessibility tree, and the walk only looked for 140 s until its bound.
  test(
    'a walk that sees none of its views acts by turns after the idle rounds',
    () {
      final walk = PhotosWalk(idleRounds: 3);
      final taken = <PhotosStep>[];
      for (var round = 0; round < 12; round++) {
        taken.addAll(walk.next(const PhotosView()));
      }
      expect(taken, [
        PhotosStep.swipeUp,
        PhotosStep.reopen,
        PhotosStep.swipeUp,
        PhotosStep.reopen,
      ]);
      expect(walk.described, 'swipe up x2, reopen x2');
    },
  );

  test(
    'an answered prompt and a step of the walk start the idle rounds anew',
    () {
      final walk = PhotosWalk(idleRounds: 3);
      final rounds = [
        const PhotosView(),
        const PhotosView(),
        const PhotosView(answeredPrompt: true),
        const PhotosView(),
        const PhotosView(),
        const PhotosView(newestExists: true),
        const PhotosView(),
        const PhotosView(),
      ];
      final taken = [for (final v in rounds) ...walk.next(v)];
      expect(taken, [PhotosStep.swipeUp]);
      expect(walk.next(const PhotosView()), [PhotosStep.swipeUp]);
    },
  );

  test('a photo on screen is not idle', () {
    final walk = PhotosWalk(idleRounds: 2);
    for (var round = 0; round < 6; round++) {
      final x = 0.1 * round;
      expect(walk.next(PhotosView(newest: Offset(x, 0.5))), isEmpty);
    }
  });

  // PR run 42178688293 (jobs 127763141712 and 127782084893) and main run 42044761383: the walk
  // tapped the newest photo, Photos showed its viewer without the Share button on screen, and the
  // walk, which saw the grid cells under the viewer, waited for the photo again and tapped it a
  // second time only shortly before its bound (V1-08).
  test('the viewer without Share on screen is tapped to show its bars', () {
    final walk = PhotosWalk();
    expect(walk.next(const PhotosView(viewer: true)), isEmpty);
    expect(walk.next(const PhotosView(viewer: true)), [PhotosStep.showBars]);
    expect(walk.next(const PhotosView(viewer: true)), isEmpty);
    expect(walk.next(const PhotosView(viewer: true)), [PhotosStep.showBars]);
    expect(walk.next(const PhotosView(share: Offset(0.1, 0.9))), [
      PhotosStep.tapShare,
    ]);
    expect(walk.described, 'bars x2');
  });

  test('the viewer is not idle and is never swiped', () {
    final walk = PhotosWalk(idleRounds: 2);
    final taken = [
      for (var round = 0; round < 6; round++)
        ...walk.next(const PhotosView(viewer: true, libraryAbove: true)),
    ];
    expect(taken, everyElement(PhotosStep.showBars));
  });

  test('an answered prompt makes the photo wait for two more rounds', () {
    final walk = PhotosWalk();
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.85))), isEmpty);
    expect(
      walk.next(
        const PhotosView(newest: Offset(0.9, 0.85), answeredPrompt: true),
      ),
      isEmpty,
    );
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.85))), isEmpty);
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.85))), [
      PhotosStep.tapPhoto,
    ]);
  });

  // Main run 46681351342: Photos opened with a tip ("Sort by Recents") in a popover over the
  // library; the tree showed only the tip, and the walk swiped and looked until its bound.
  test('an overlay is closed before any other step and counted', () {
    final walk = PhotosWalk(idleRounds: 2);
    const tip = PhotosView(
      dismiss: Offset(0.8, 0.8),
      newest: Offset(0.9, 0.7),
      libraryAbove: true,
    );
    expect(walk.next(tip), [PhotosStep.dismissOverlay]);
    expect(walk.next(tip), [PhotosStep.dismissOverlay]);
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.7))), isEmpty);
    expect(walk.next(const PhotosView(newest: Offset(0.9, 0.7))), [
      PhotosStep.tapPhoto,
    ]);
    expect(walk.described, 'overlay x2, photo x1');
  });

  test('a header shown after an overlay is still closed', () {
    final walk = PhotosWalk();
    expect(walk.next(const PhotosView(dismiss: Offset(0.8, 0.8))), [
      PhotosStep.dismissOverlay,
    ]);
    expect(walk.next(const PhotosView(headerClose: true, libraryTab: true)), [
      PhotosStep.closeHeader,
      PhotosStep.libraryTab,
    ]);
  });

  group('readPhotosView', () {
    const screen = Rect.fromLTRB(0, 0, 402, 874);

    PhotosElement app(List<PhotosElement> children) => PhotosElement(
      type: 'application',
      label: 'Photos',
      frame: screen,
      children: children,
    );

    PhotosElement cell(String label, Rect frame) => PhotosElement(
      type: 'image',
      identifier: 'PXGGridLayout-Info',
      label: label,
      frame: frame,
    );

    // The grid under the viewer, as Photos keeps it in the tree while its viewer shows.
    final grid = PhotosElement(
      type: 'other',
      identifier: 'PXGGridLayout-Group',
      frame: screen,
      children: [
        cell(
          'Photo, October 09, 2009, 9:09 PM',
          const Rect.fromLTRB(242, 620, 321, 699),
        ),
        cell(
          'Photo, November 06, 7:09 AM',
          const Rect.fromLTRB(323, 701, 402, 780),
        ),
      ],
    );

    PhotosElement viewer({required bool bars}) => PhotosElement(
      type: 'scrollView',
      identifier: 'OneUpMainPagingView',
      frame: screen,
      children: [
        const PhotosElement(
          type: 'image',
          label: 'Photo, November 06, 7:09 AM',
          frame: Rect.fromLTRB(0, 300, 402, 600),
        ),
        const PhotosElement(
          type: 'button',
          label: 'Back',
          frame: Rect.fromLTRB(16, 62, 60, 106),
        ),
        const PhotosElement(
          type: 'button',
          label: 'More',
          frame: Rect.fromLTRB(342, 62, 386, 106),
        ),
        PhotosElement(
          type: 'button',
          label: 'Share',
          frame: bars
              ? const Rect.fromLTRB(32, 800, 78, 846)
              : const Rect.fromLTRB(32, 900, 78, 946),
          children: [
            PhotosElement(
              type: 'image',
              identifier: 'square.and.arrow.up',
              label: 'Share',
              frame: bars
                  ? const Rect.fromLTRB(40, 808, 70, 838)
                  : const Rect.fromLTRB(40, 908, 70, 938),
            ),
          ],
        ),
      ],
    );

    test('the viewer with its bars shows the Share button on screen', () {
      final view = readPhotosView(app([grid, viewer(bars: true)]));
      expect(view.share, const Offset(55 / 402, 823 / 874));
      expect(view.viewer, isTrue);
    });

    test('the viewer without its bars has no Share on screen', () {
      final view = readPhotosView(app([grid, viewer(bars: false)]));
      expect(view.share, isNull);
      expect(view.viewer, isTrue);
      // The grid stays in the tree under the viewer; the walk reads the viewer first.
      expect(view.newest, const Offset(362.5 / 402, 740.5 / 874));
    });

    test('the photo of a viewer without a Share button is no newest photo', () {
      const bare = PhotosElement(
        type: 'scrollView',
        identifier: 'OneUpMainPagingView',
        frame: screen,
        children: [
          PhotosElement(
            type: 'image',
            label: 'Photo, November 06, 7:09 AM',
            frame: Rect.fromLTRB(0, 300, 402, 600),
          ),
        ],
      );
      final view = readPhotosView(app(const [bare]));
      expect(view.viewer, isTrue);
      expect(view.share, isNull);
      expect(view.newestExists, isFalse);
    });

    test('a viewer off screen is not the viewer', () {
      final view = readPhotosView(
        app([
          grid,
          const PhotosElement(
            type: 'scrollView',
            identifier: 'OneUpMainPagingView',
            frame: Rect.fromLTRB(402, 0, 804, 874),
          ),
        ]),
      );
      expect(view.viewer, isFalse);
      expect(view.newest, const Offset(362.5 / 402, 740.5 / 874));
    });

    test('the grid gives its last cell as the newest photo', () {
      final view = readPhotosView(app([grid]));
      expect(view.viewer, isFalse);
      expect(view.share, isNull);
      expect(view.newest, const Offset(362.5 / 402, 740.5 / 874));
      expect(view.newestExists, isTrue);
    });

    test('a newest photo off screen exists without a center', () {
      final view = readPhotosView(
        app([
          PhotosElement(
            frame: screen,
            children: [
              cell(
                'Photo, November 06, 7:09 AM',
                const Rect.fromLTRB(323, 937, 402, 1016),
              ),
            ],
          ),
        ]),
      );
      expect(view.newest, isNull);
      expect(view.newestExists, isTrue);
    });

    test('without grid cells the last image labelled as a photo counts', () {
      final view = readPhotosView(
        app([
          const PhotosElement(
            type: 'image',
            label: 'Photo, March 13, 2011, 12:17 AM',
            frame: Rect.fromLTRB(0, 100, 100, 200),
          ),
          const PhotosElement(
            type: 'image',
            label: 'Photo, November 06, 7:09 AM',
            frame: Rect.fromLTRB(100, 100, 200, 200),
          ),
        ]),
      );
      expect(view.newest, const Offset(150 / 402, 150 / 874));
    });

    test('the library views are read by their identifiers', () {
      final view = readPhotosView(
        app(const [
          PhotosElement(
            type: 'button',
            identifier: 'header.closeButton',
            frame: Rect.fromLTRB(350, 60, 390, 100),
          ),
          PhotosElement(
            type: 'button',
            identifier: 'LibraryTab',
            frame: Rect.fromLTRB(0, 800, 100, 874),
          ),
          PhotosElement(
            type: 'button',
            identifier: 'all_photos_grid',
            label: 'Library',
            frame: Rect.fromLTRB(0, 0, 402, 586),
          ),
        ]),
        answeredPrompt: true,
      );
      expect(view.headerClose, isTrue);
      expect(view.libraryTab, isTrue);
      expect(view.libraryAbove, isTrue);
      expect(view.answeredPrompt, isTrue);
      expect(view.viewer, isFalse);
    });

    // The tree of main run 46681351342 (apps (iOS), share_image_from_photos_test): the
    // popover's dismiss region and, beside it, the tip; the dump shows no parent of the button.
    List<PhotosElement> tipTree({
      Rect close = const Rect.fromLTRB(295, 685, 339, 729),
      bool buttonInTip = true,
    }) {
      final button = PhotosElement(
        type: 'button',
        identifier: 'xmark',
        label: 'Close',
        frame: close,
      );
      return [
        const PhotosElement(
          identifier: 'PopoverDismissRegion',
          label: 'dismiss popup',
          frame: screen,
        ),
        PhotosElement(
          frame: screen,
          children: [
            PhotosElement(
              identifier: 'TipView',
              frame: const Rect.fromLTRB(19, 682, 339, 787),
              children: [
                const PhotosElement(
                  type: 'staticText',
                  label: 'Sort by Recents',
                  frame: Rect.fromLTRB(32, 696, 158, 716),
                ),
                if (buttonInTip) button,
              ],
            ),
            if (!buttonInTip) PhotosElement(frame: screen, children: [button]),
          ],
        ),
      ];
    }

    test('the close button of a tip is read with its center', () {
      for (final inTip in [true, false]) {
        final view = readPhotosView(app(tipTree(buttonInTip: inTip)));
        expect(view.dismiss, const Offset(317 / 402, 707 / 874));
        expect(view.newestExists, isFalse);
      }
    });

    test('a close button outside a tip or off screen closes nothing', () {
      expect(
        readPhotosView(
          app([
            grid,
            const PhotosElement(
              type: 'button',
              label: 'Close',
              frame: Rect.fromLTRB(295, 685, 339, 729),
            ),
          ]),
        ).dismiss,
        isNull,
      );
      expect(
        readPhotosView(
          app([
            grid,
            ...tipTree(close: const Rect.fromLTRB(295, 100, 339, 144)),
          ]),
        ).dismiss,
        isNull,
      );
      // A tip that reaches below the screen, with its close button off screen.
      expect(
        readPhotosView(
          app([
            PhotosElement(
              identifier: 'TipView',
              frame: const Rect.fromLTRB(19, 840, 339, 960),
              children: [
                PhotosElement(
                  type: 'button',
                  label: 'Close',
                  frame: const Rect.fromLTRB(295, 900, 339, 944),
                ),
              ],
            ),
          ]),
        ).dismiss,
        isNull,
      );
    });

    // The tree of run 46812817352 (apps (iOS), share_image_from_photos_test), as the failure
    // printed it: after the tap on Share, Photos showed its welcome sheet over everything.
    List<PhotosElement> welcomeTree({String button = 'Continue'}) => [
      PhotosElement(
        frame: screen,
        children: [
          const PhotosElement(
            type: 'staticText',
            label: 'What’s New in Photos',
            frame: Rect.fromLTRB(24, 151, 378, 191),
          ),
          const PhotosElement(
            label:
                'All-New Design, Find your photos and videos faster with '
                'automatic organization and a familiar grid layout.',
            frame: Rect.fromLTRB(24, 221, 378, 299),
          ),
          const PhotosElement(
            label:
                'New Collections, Browse your library by recent days and your '
                'favorite groups of people, trips, and more.',
            frame: Rect.fromLTRB(24, 325, 378, 403),
          ),
          const PhotosElement(
            label:
                'Fully Customizable, Organize the Photos app by reordering '
                'collections and pinning items for easy access.',
            frame: Rect.fromLTRB(24, 429, 378, 507),
          ),
          const PhotosElement(
            label: 'Vertical scroll bar, 1 page',
            frame: Rect.fromLTRB(369, 72, 399, 711),
          ),
          const PhotosElement(
            label: 'Horizontal scroll bar, 1 page',
            frame: Rect.fromLTRB(0, 678, 402, 708),
          ),
          PhotosElement(
            type: 'button',
            label: button,
            frame: const Rect.fromLTRB(24, 735, 378, 785),
            children: [
              PhotosElement(
                type: 'staticText',
                label: button,
                frame: const Rect.fromLTRB(165, 750, 237, 770),
              ),
            ],
          ),
        ],
      ),
    ];

    test('the welcome sheet of Photos is closed by its button', () {
      final view = readPhotosView(app(welcomeTree()));
      expect(view.dismiss, const Offset(201 / 402, 760 / 874));
      expect(view.share, isNull);
      expect(view.newestExists, isFalse);
    });

    test('the only button of a screen without the walk\'s views closes it', () {
      // The shape counts, not the text: a sheet with a label the walk does not know.
      final view = readPhotosView(app(welcomeTree(button: 'Start Exploring')));
      expect(view.dismiss, const Offset(201 / 402, 760 / 874));
    });

    test('a single unknown button beside the walk\'s views closes nothing', () {
      final view = readPhotosView(
        app([grid, ...welcomeTree(button: 'Start Exploring')]),
      );
      expect(view.dismiss, isNull);
      expect(view.newest, const Offset(362.5 / 402, 740.5 / 874));
    });

    test('a closing label over the viewer comes before its Share button', () {
      final view = readPhotosView(
        app([grid, viewer(bars: true), ...welcomeTree()]),
      );
      expect(view.share, isNotNull);
      expect(view.dismiss, const Offset(201 / 402, 760 / 874));
      expect(PhotosWalk().next(view), [PhotosStep.dismissOverlay]);
    });

    test('a button off screen closes nothing', () {
      final view = readPhotosView(
        app(const [
          PhotosElement(
            type: 'button',
            label: 'Continue',
            frame: Rect.fromLTRB(24, 900, 378, 950),
          ),
        ]),
      );
      expect(view.dismiss, isNull);
    });

    test('a tree without a frame shows nothing', () {
      final view = readPhotosView(const PhotosElement(frame: Rect.zero));
      expect(view.viewer, isFalse);
      expect(view.share, isNull);
      expect(view.newest, isNull);
    });
  });

  // Run 46812817352: the welcome sheet came after the tap on Share and hid the share sheet.
  test(
    'after the tap on Share an overlay is closed and Share tapped again',
    () {
      const overlay = PhotosView(
        dismiss: Offset(0.5, 0.87),
        share: Offset(0.14, 0.94),
      );
      const viewer = PhotosView(share: Offset(0.14, 0.94), viewer: true);
      expect(
        shareSheetStep(overlay, afterDismiss: false),
        PhotosStep.dismissOverlay,
      );
      expect(shareSheetStep(viewer, afterDismiss: true), PhotosStep.tapShare);
      // Without a close before, a Share button on screen means the sheet is still on its way.
      expect(shareSheetStep(viewer, afterDismiss: false), isNull);
      expect(shareSheetStep(const PhotosView(), afterDismiss: true), isNull);
    },
  );

  // Run 53235340167: the tap on Share landed, its answer did not.
  test(
    'only a tap whose connection closed before the answer counts as made',
    () {
      const closed = 'Connection closed before full header was received';
      const uri = 'uri=http://localhost:8081';
      expect(
        tapAnswerLost(_Error('ClientException: $closed, $uri/tapAt')),
        isTrue,
      );
      for (final other in [
        'ClientException: $closed, $uri/getNativeViews',
        'ClientException with SocketException: Connection refused, $uri/tapAt',
        'PatrolActionException: tapAt() failed with $closed',
        'TimeoutException after 0:04:00.000000: Future not completed',
      ]) {
        expect(tapAnswerLost(_Error(other)), isFalse, reason: other);
      }
    },
  );
}

class _Error implements Exception {
  const _Error(this.text);

  final String text;

  @override
  String toString() => text;
}
