// SPDX-License-Identifier: Apache-2.0
#pragma once

/// @file
/// The monitors of the desktop and the choice of the one a session shows
/// (docs/design/cu-monitors.md, decisions.d/FIX-CU-MONITOR.md, 27 6.5 item 1). Pure logic over what
/// the platform reports, so the rule runs against fakes and the shared vectors
/// (services/host/testdata/computer/screen-vectors.json), which the Swift helper runs too.

#include <cstddef>
#include <optional>
#include <string>
#include <vector>

#include "bothy/helper/platform.hpp"

namespace bothy::helper {

/// The most windows the overview lists; the rest is cut off at the back.
constexpr std::size_t kMaxOverviewWindows = 40;

/// The state of the frontmost window as the agent learns it.
enum class FrontState {
  Visible,    ///< on its monitor and not covered
  Covered,    ///< on its monitor, but a window in front of it covers it entirely
  Minimized,  ///< minimized; its monitor is the one it returns to
  Hidden,     ///< there is a frontmost window, but it is not shown (cloaked, invisible)
  None,       ///< no frontmost window, or the desktop itself
};

/// @return the name of the state in the channel (`visible`, `covered`, `minimized`, `hidden`,
///         `none`).
const char* front_state_name(FrontState state);

/// A monitor in the order of the overview: numbered from 1, left to right by the left edge, then
/// top to bottom.
struct NumberedMonitor {
  ScreenInfo screen;   ///< its geometry
  bool main = false;   ///< the main monitor
};

/// A window of the overview.
struct OverviewWindow {
  AppIdentity app;              ///< the app
  std::size_t monitor = 0;      ///< number of its monitor (1-based)
  FrontState state = FrontState::Visible;  ///< Visible, Covered or Minimized
  bool frontmost = false;       ///< the frontmost window
};

/// Everything the `screens` answer carries.
struct Overview {
  std::vector<NumberedMonitor> monitors;  ///< numbered from 1 by position
  std::vector<OverviewWindow> windows;    ///< front to back, at most kMaxOverviewWindows
};

/// The monitor a session shows and what the agent learns about it (the `view` member of `done`).
struct View {
  ScreenInfo screen;                ///< the monitor's geometry
  std::size_t monitor = 0;          ///< its number (1-based)
  std::size_t count = 0;            ///< how many monitors there are
  bool main = false;                ///< it is the main monitor
  bool chosen = false;              ///< the agent chose it; false: it follows the frontmost window
  FrontState front = FrontState::None;  ///< the frontmost window's state
  std::size_t front_monitor = 0;    ///< number of the frontmost window's monitor, 0 for none
};

/// @return the monitors numbered by position (decision 2 of the design).
std::vector<NumberedMonitor> number_monitors(const DesktopInfo& desktop);

/// @return the overview: numbered monitors and the windows with their monitor and state.
Overview overview(const DesktopInfo& desktop);

/// The choice of one session: a pinned monitor or following the frontmost window, and the monitor
/// shown last. One instance per session; reset() at every new session.
class ScreenChooser {
 public:
  /// Forgets the pin and the monitor shown last.
  void reset();
  /// Ends the pin when the platform reports no monitor: a pinned monitor that is gone ends the
  /// pin, also when the same geometry comes back later in the session.
  void lost();
  /// Pins the monitor `number` of the current numbering; 0 returns to following.
  /// @return false when the number names no monitor (answered `invalid_action`).
  bool choose(const DesktopInfo& desktop, std::size_t number);
  /// The monitor to show now (decisions 3 and 4 of the design); remembers it as the one shown
  /// last. A pinned monitor that is gone ends the pin.
  /// @return std::nullopt when the platform reports no monitor.
  std::optional<View> view(const DesktopInfo& desktop);

 private:
  std::optional<ScreenInfo> pinned_;
  std::optional<ScreenInfo> last_;
};

}  // namespace bothy::helper
