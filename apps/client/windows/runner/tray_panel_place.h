// SPDX-License-Identifier: Apache-2.0
//
// Where the panel of the notification area icon opens (tray_panel.h; docs/decisions.d/CA-25.md).
// Header-only and without <windows.h>, so the host compiler can test it
// (test/tray_panel_place_test.cpp).
#ifndef RUNNER_TRAY_PANEL_PLACE_H_
#define RUNNER_TRAY_PANEL_PLACE_H_

#include <algorithm>

namespace tray_panel_place {

struct Rect {
  int left;
  int top;
  int right;
  int bottom;
};

// The panel of |width| by |height| next to the click at |x|, |y|, inside |work| (the monitor
// without its taskbar) with |margin| to its edges: centered over the click, above it when the
// click is in the lower half of the screen, else below it. A panel larger than the work area is
// cut to it.
inline Rect Place(int x, int y, Rect work, int width, int height, int margin) {
  width = std::min(width, work.right - work.left - 2 * margin);
  height = std::min(height, work.bottom - work.top - 2 * margin);
  const bool above = y > work.top + (work.bottom - work.top) / 2;
  const int left = std::clamp(x - width / 2, work.left + margin, work.right - margin - width);
  const int top = std::clamp(above ? y - margin - height : y + margin, work.top + margin,
                             work.bottom - margin - height);
  return {left, top, left + width, top + height};
}

}  // namespace tray_panel_place

#endif  // RUNNER_TRAY_PANEL_PLACE_H_
