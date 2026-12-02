// SPDX-License-Identifier: Apache-2.0
//
// The events of the window and of the notification area icon that the runner reports to Dart
// (desktop_shell.h; brief M4-30, 15 10.3; V3-APP-BUILD replaced the packages window_manager and
// tray_manager with it). Header-only and without <windows.h>, so the host compiler can test it
// (test/desktop_events_test.cpp); the message numbers are those of the Windows SDK.
#ifndef RUNNER_DESKTOP_EVENTS_H_
#define RUNNER_DESKTOP_EVENTS_H_

#include <cstdint>

namespace desktop_events {

// The event of `bothy/desktop_window` for |message| with |wparam|, or nullptr for none:
// `focus` and `blur` (WM_ACTIVATE), `minimize` and `restore` (WM_SIZE; |minimized| remembers
// the state, so a resize of a shown window reports nothing) and `show` and `hide`
// (WM_SHOWWINDOW). WM_CLOSE is not mapped here: the shell decides whether a close is
// prevented.
inline const char* WindowEvent(uint32_t message, uint64_t wparam, bool& minimized) {
  constexpr uint32_t kActivate = 0x0006;
  constexpr uint32_t kSize = 0x0005;
  constexpr uint32_t kShowWindow = 0x0018;
  constexpr uint64_t kInactive = 0;
  constexpr uint64_t kSizeMinimized = 1;
  switch (message) {
    case kActivate:
      return (wparam & 0xFFFF) == kInactive ? "blur" : "focus";
    case kSize:
      if (wparam == kSizeMinimized) {
        if (minimized) return nullptr;
        minimized = true;
        return "minimize";
      }
      if (!minimized) return nullptr;
      minimized = false;
      return "restore";
    case kShowWindow:
      return wparam != 0 ? "show" : "hide";
    default:
      return nullptr;
  }
}

// The event of `bothy/tray` for the mouse message in the low word of |lparam| of the icon's
// callback message: `iconClick` for the left button, `iconRightClick` for the right one (both
// on release, as the shell's own icons react), else nullptr.
inline const char* TrayEvent(int64_t lparam) {
  constexpr uint32_t kLeftButtonUp = 0x0202;
  constexpr uint32_t kRightButtonUp = 0x0205;
  switch (static_cast<uint32_t>(lparam & 0xFFFF)) {
    case kLeftButtonUp:
      return "iconClick";
    case kRightButtonUp:
      return "iconRightClick";
    default:
      return nullptr;
  }
}

// The command ID of menu entry |index| of the tray menu; 0 is "no entry chosen" of
// TrackPopupMenu, so the IDs start above it.
constexpr uint32_t kFirstMenuCommand = 1;

inline uint32_t MenuCommand(uint32_t index) { return kFirstMenuCommand + index; }

// The index of the entry of |command|, or -1 when |command| (0 when the menu was dismissed)
// names none of |count| entries.
inline int64_t MenuIndex(uint32_t command, uint32_t count) {
  if (command < kFirstMenuCommand || command - kFirstMenuCommand >= count) return -1;
  return static_cast<int64_t>(command - kFirstMenuCommand);
}

}  // namespace desktop_events

#endif  // RUNNER_DESKTOP_EVENTS_H_
