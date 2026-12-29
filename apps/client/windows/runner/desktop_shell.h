// SPDX-License-Identifier: Apache-2.0
#ifndef RUNNER_DESKTOP_SHELL_H_
#define RUNNER_DESKTOP_SHELL_H_

#include <flutter/binary_messenger.h>
#include <flutter/encodable_value.h>
#include <flutter/method_channel.h>
#include <windows.h>

#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <vector>

// The window in the notification area for Dart (brief M4-30, docs/spec/15-client-architecture.md
// 10.3; V3-APP-BUILD replaced the packages window_manager and tray_manager with it):
//
// - `bothy/desktop_window`: `start` with `preventClose` (a close then only reports `close` and
//   the window stays; answers false while a window that started hidden is still hidden), `hide`, `show` (restores a minimized window and brings it to the front)
//   and `destroy` (ends the window and with it the app, after the call has returned); the runner
//   calls `event` with `close`, `focus`, `blur`, `minimize`, `restore`, `show` or `hide`
//   (desktop_events.h).
// - `bothy/tray`: `show` with `tooltip` and `items` (a list of maps with `key` and `label`, or
//   `separator`) puts the icon of the runner (IDI_APP_ICON), or the PNG `icon` that Dart drew
//   (docs/decisions.d/CA-25.md), into the notification area or changes it, `popUpMenu` opens the menu at the cursor, `destroy` removes the icon; the runner
//   calls `iconClick`, `iconRightClick` and `itemClick` with the key of the chosen entry.
class DesktopShell {
 public:
  // The callback message of the icon and the message that ends the window after `destroy`.
  static constexpr UINT kTrayMessage = WM_APP + 0x31;
  static constexpr UINT kDestroyMessage = WM_APP + 0x32;
  // The ID of the icon, with the window its key at the system.
  static constexpr UINT kIconId = 1;

  // |started_hidden|: the runner does not show the window by itself (start_hidden.h).
  DesktopShell(flutter::BinaryMessenger* messenger, HWND window, bool started_hidden);
  ~DesktopShell();

  DesktopShell(const DesktopShell&) = delete;
  DesktopShell& operator=(const DesktopShell&) = delete;

  // Handles |message| of the top-level window; a value when the message is consumed.
  std::optional<LRESULT> HandleMessage(HWND window, UINT message, WPARAM wparam,
                                       LPARAM lparam);

 private:
  struct MenuEntry {
    std::string key;  // empty for a separator
    std::wstring label;
  };

  void WindowEvent(const char* name);
  void TrayEvent(const char* name, const std::string* key = nullptr);
  bool ShowIcon(const std::wstring& tooltip);
  // Takes the drawn icon |png|, or the icon of the runner with nullptr.
  void SetIcon(const std::vector<uint8_t>* png);
  void RemoveIcon();
  void PopUpMenu();

  HWND window_;
  std::unique_ptr<flutter::MethodChannel<flutter::EncodableValue>> window_channel_;
  std::unique_ptr<flutter::MethodChannel<flutter::EncodableValue>> tray_channel_;
  bool prevent_close_ = false;
  bool minimized_ = false;
  bool icon_added_ = false;
  std::vector<MenuEntry> menu_;
  std::wstring tooltip_;
  HICON drawn_ = nullptr;
  // The message Explorer broadcasts when it starts again; the icon is added once more then.
  UINT taskbar_created_ = 0;
};

#endif  // RUNNER_DESKTOP_SHELL_H_
