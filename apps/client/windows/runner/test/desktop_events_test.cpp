// SPDX-License-Identifier: Apache-2.0
//
// Tests of desktop_events.h with the host C++ compiler (run_tests.sh, `make runner-test`;
// V3-APP-BUILD): the window messages become the events of `bothy/desktop_window`, the mouse
// messages of the notification area icon those of `bothy/tray`, and the menu commands map back
// to their entries.
#include "../desktop_events.h"

#include <cstdint>
#include <cstdio>
#include <cstring>

namespace {

int failures = 0;

void Expect(const char* name, const char* got, const char* want) {
  const bool same = (got == nullptr || want == nullptr) ? got == want : std::strcmp(got, want) == 0;
  if (!same) {
    ++failures;
    std::printf("FAIL %s: got %s, want %s\n", name, got ? got : "(none)", want ? want : "(none)");
  } else {
    std::printf("ok   %s\n", name);
  }
}

void ExpectInt(const char* name, int64_t got, int64_t want) {
  if (got != want) {
    ++failures;
    std::printf("FAIL %s: got %lld, want %lld\n", name, static_cast<long long>(got),
                static_cast<long long>(want));
  } else {
    std::printf("ok   %s\n", name);
  }
}

constexpr uint32_t kActivate = 0x0006;
constexpr uint32_t kSize = 0x0005;
constexpr uint32_t kShowWindow = 0x0018;
constexpr uint32_t kClose = 0x0010;

}  // namespace

int main() {
  using desktop_events::MenuCommand;
  using desktop_events::MenuIndex;
  using desktop_events::TrayEvent;
  using desktop_events::WindowEvent;
  bool minimized = false;
  // WA_ACTIVE (1) and WA_CLICKACTIVE (2) focus, WA_INACTIVE (0) blurs; the high word carries
  // the minimized state of the window and does not change the event.
  Expect("activate focuses", WindowEvent(kActivate, 1, minimized), "focus");
  Expect("click activate focuses", WindowEvent(kActivate, 2, minimized), "focus");
  Expect("inactive blurs", WindowEvent(kActivate, 0, minimized), "blur");
  Expect("inactive while minimized blurs", WindowEvent(kActivate, 0x10000, minimized), "blur");
  // A resize of a shown window reports nothing; minimize and restore once each.
  Expect("a resize is no event", WindowEvent(kSize, 0, minimized), nullptr);
  Expect("minimize", WindowEvent(kSize, 1, minimized), "minimize");
  Expect("a second minimize is no event", WindowEvent(kSize, 1, minimized), nullptr);
  Expect("restore", WindowEvent(kSize, 0, minimized), "restore");
  Expect("minimize again", WindowEvent(kSize, 1, minimized), "minimize");
  Expect("maximize from minimized restores", WindowEvent(kSize, 2, minimized), "restore");
  Expect("a maximize of a shown window is no event", WindowEvent(kSize, 2, minimized), nullptr);
  Expect("show", WindowEvent(kShowWindow, 1, minimized), "show");
  Expect("hide", WindowEvent(kShowWindow, 0, minimized), "hide");
  Expect("close is the shell's", WindowEvent(kClose, 0, minimized), nullptr);
  // The icon: release of the left and right button; moves and presses are no event.
  Expect("left click", TrayEvent(0x0202), "iconClick");
  Expect("right click", TrayEvent(0x0205), "iconRightClick");
  Expect("left press is no event", TrayEvent(0x0201), nullptr);
  Expect("a move is no event", TrayEvent(0x0200), nullptr);
  Expect("the high word is ignored", TrayEvent(0x12340202), "iconClick");
  // Menu commands: 0 is "dismissed".
  ExpectInt("first entry", MenuIndex(MenuCommand(0), 3), 0);
  ExpectInt("last entry", MenuIndex(MenuCommand(2), 3), 2);
  ExpectInt("dismissed", MenuIndex(0, 3), -1);
  ExpectInt("beyond the menu", MenuIndex(MenuCommand(3), 3), -1);
  return failures == 0 ? 0 : 1;
}
