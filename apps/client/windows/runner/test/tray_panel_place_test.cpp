// SPDX-License-Identifier: Apache-2.0
//
// Tests of tray_panel_place.h with the host C++ compiler (run_tests.sh, `make runner-test`;
// docs/decisions.d/CA-25.md): the panel stays inside the work area wherever the taskbar is.
#include "../tray_panel_place.h"

#include <cstdio>

namespace {

int failures = 0;

using tray_panel_place::Place;
using tray_panel_place::Rect;

void Expect(const char* name, Rect got, Rect want) {
  const bool same = got.left == want.left && got.top == want.top && got.right == want.right &&
                    got.bottom == want.bottom;
  if (!same) ++failures;
  std::printf("%s %s: %d,%d,%d,%d\n", same ? "ok  " : "FAIL", name, got.left, got.top, got.right,
              got.bottom);
}

}  // namespace

int main() {
  // The taskbar at the bottom, the icon at the right edge: the panel ends at the margin.
  Expect("bottom right", Place(1850, 1060, {0, 0, 1920, 1040}, 460, 400, 8),
         {1452, 632, 1912, 1032});
  // Away from the edges it is centered over the click.
  Expect("bottom middle", Place(900, 1060, {0, 0, 1920, 1040}, 460, 400, 8),
         {670, 632, 1130, 1032});
  Expect("taskbar at the top", Place(1850, 10, {0, 40, 1920, 1080}, 460, 400, 8),
         {1452, 48, 1912, 448});
  Expect("taskbar at the left", Place(20, 1000, {60, 0, 1920, 1080}, 460, 400, 8),
         {68, 592, 528, 992});
  // A monitor left of the main one has negative coordinates.
  Expect("second monitor", Place(-50, 1060, {-1920, 0, 0, 1040}, 460, 400, 8),
         {-468, 632, -8, 1032});
  Expect("larger than the screen", Place(300, 460, {0, 0, 400, 440}, 460, 900, 8),
         {8, 8, 392, 432});
  return failures == 0 ? 0 : 1;
}
