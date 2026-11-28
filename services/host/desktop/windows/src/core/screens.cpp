// SPDX-License-Identifier: Apache-2.0

#include "bothy/helper/screens.hpp"

#include <algorithm>
#include <limits>

namespace bothy::helper {

namespace {

bool same(const ScreenInfo& a, const ScreenInfo& b) {
  return a.x == b.x && a.y == b.y && a.width == b.width && a.height == b.height && a.scale == b.scale;
}

Rect rect_of(const ScreenInfo& s) { return Rect{s.x, s.y, s.width, s.height}; }

// The intersection of two rectangles; width or height 0 when they do not meet.
Rect intersect(const Rect& a, const Rect& b) {
  double x0 = std::max(a.x, b.x), y0 = std::max(a.y, b.y);
  double x1 = std::min(a.x + a.width, b.x + b.width), y1 = std::min(a.y + a.height, b.y + b.height);
  if (x1 <= x0 || y1 <= y0) return Rect{x0, y0, 0, 0};
  return Rect{x0, y0, x1 - x0, y1 - y0};
}

double area(const Rect& r) { return r.width * r.height; }

bool contains(const Rect& outer, const Rect& inner) {
  return inner.x >= outer.x && inner.y >= outer.y && inner.x + inner.width <= outer.x + outer.width &&
         inner.y + inner.height <= outer.y + outer.height;
}

// Squared distance between two rectangles, 0 when they meet.
double distance2(const Rect& a, const Rect& b) {
  double dx = std::max({0.0, b.x - (a.x + a.width), a.x - (b.x + b.width)});
  double dy = std::max({0.0, b.y - (a.y + a.height), a.y - (b.y + b.height)});
  return dx * dx + dy * dy;
}

// Index (0-based, in numbered order) of the monitor that holds the largest part of r, else the
// nearest one; the lower number wins a tie.
std::size_t monitor_of(const Rect& r, const std::vector<NumberedMonitor>& monitors) {
  std::size_t best = 0;
  double best_area = 0;
  for (std::size_t i = 0; i < monitors.size(); ++i) {
    double a = area(intersect(r, rect_of(monitors[i].screen)));
    if (a > best_area) {
      best_area = a;
      best = i;
    }
  }
  if (best_area > 0) return best;
  double best_d = std::numeric_limits<double>::infinity();
  for (std::size_t i = 0; i < monitors.size(); ++i) {
    double d = distance2(r, rect_of(monitors[i].screen));
    if (d < best_d) {
      best_d = d;
      best = i;
    }
  }
  return best;
}

// The state of window i of the list: minimized, covered by a window in front of it, or visible.
FrontState state_of(const std::vector<WindowInfo>& windows, std::size_t i, const Rect& monitor) {
  const WindowInfo& w = windows[i];
  if (w.minimized) return FrontState::Minimized;
  // A maximized window reaches a few pixels past its monitor; only the part on the monitor counts.
  Rect visible = intersect(w.rect, monitor);
  if (area(visible) <= 0) visible = w.rect;
  for (std::size_t j = 0; j < i; ++j) {
    if (!windows[j].minimized && contains(windows[j].rect, visible)) return FrontState::Covered;
  }
  return FrontState::Visible;
}

struct Front {
  FrontState state = FrontState::None;
  std::size_t monitor = 0;  // 0-based index in numbered order; valid for every state but None, Hidden
};

Front front_of(const DesktopInfo& desktop, const std::vector<NumberedMonitor>& monitors) {
  for (std::size_t i = 0; i < desktop.windows.size(); ++i) {
    if (!desktop.windows[i].frontmost) continue;
    std::size_t m = monitor_of(desktop.windows[i].rect, monitors);
    return Front{state_of(desktop.windows, i, rect_of(monitors[m].screen)), m};
  }
  return Front{desktop.front_hidden ? FrontState::Hidden : FrontState::None, 0};
}

}  // namespace

const char* front_state_name(FrontState state) {
  switch (state) {
    case FrontState::Visible: return "visible";
    case FrontState::Covered: return "covered";
    case FrontState::Minimized: return "minimized";
    case FrontState::Hidden: return "hidden";
    case FrontState::None: return "none";
  }
  return "none";
}

std::vector<NumberedMonitor> number_monitors(const DesktopInfo& desktop) {
  std::vector<NumberedMonitor> out;
  for (std::size_t i = 0; i < desktop.monitors.size(); ++i) {
    const ScreenInfo& s = desktop.monitors[i];
    if (!(s.width > 0) || !(s.height > 0)) continue;
    out.push_back(NumberedMonitor{s, i == desktop.main});
  }
  std::stable_sort(out.begin(), out.end(), [](const NumberedMonitor& a, const NumberedMonitor& b) {
    if (a.screen.x != b.screen.x) return a.screen.x < b.screen.x;
    return a.screen.y < b.screen.y;
  });
  return out;
}

Overview overview(const DesktopInfo& desktop) {
  Overview o;
  o.monitors = number_monitors(desktop);
  if (o.monitors.empty()) return o;
  for (std::size_t i = 0; i < desktop.windows.size() && o.windows.size() < kMaxOverviewWindows; ++i) {
    const WindowInfo& w = desktop.windows[i];
    std::size_t m = monitor_of(w.rect, o.monitors);
    o.windows.push_back(OverviewWindow{w.app, m + 1, state_of(desktop.windows, i, rect_of(o.monitors[m].screen)),
                                       w.frontmost});
  }
  return o;
}

void ScreenChooser::reset() {
  pinned_.reset();
  last_.reset();
}

void ScreenChooser::lost() { pinned_.reset(); }

bool ScreenChooser::choose(const DesktopInfo& desktop, std::size_t number) {
  if (number == 0) {
    pinned_.reset();
    return true;
  }
  std::vector<NumberedMonitor> monitors = number_monitors(desktop);
  if (number > monitors.size()) return false;
  pinned_ = monitors[number - 1].screen;
  return true;
}

std::optional<View> ScreenChooser::view(const DesktopInfo& desktop) {
  std::vector<NumberedMonitor> monitors = number_monitors(desktop);
  if (monitors.empty()) {
    lost();
    return std::nullopt;
  }
  auto find = [&](const std::optional<ScreenInfo>& s) -> std::optional<std::size_t> {
    if (!s) return std::nullopt;
    for (std::size_t i = 0; i < monitors.size(); ++i)
      if (same(monitors[i].screen, *s)) return i;
    return std::nullopt;
  };
  Front front = front_of(desktop, monitors);
  View v;
  v.count = monitors.size();
  v.front = front.state;
  v.front_monitor = front.state == FrontState::None || front.state == FrontState::Hidden ? 0 : front.monitor + 1;
  std::optional<std::size_t> shown = find(pinned_);
  if (shown) {
    v.chosen = true;
  } else {
    pinned_.reset();  // a pinned monitor that is gone ends the pin
    if (front.state == FrontState::Visible || front.state == FrontState::Covered) shown = front.monitor;
    if (!shown) shown = find(last_);
    if (!shown) {
      for (std::size_t i = 0; i < monitors.size(); ++i)
        if (monitors[i].main) shown = i;
    }
    if (!shown) shown = 0;
  }
  v.monitor = *shown + 1;
  v.screen = monitors[*shown].screen;
  v.main = monitors[*shown].main;
  last_ = v.screen;
  return v;
}

}  // namespace bothy::helper
