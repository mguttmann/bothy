// SPDX-License-Identifier: Apache-2.0
#ifndef RUNNER_FLUTTER_WINDOW_H_
#define RUNNER_FLUTTER_WINDOW_H_

#include <flutter/dart_project.h>
#include <flutter/encodable_value.h>
#include <flutter/flutter_view_controller.h>
#include <flutter/method_channel.h>

#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "desktop_shell.h"
#include "tray_panel.h"
#include "win32_window.h"

// A window that hosts a Flutter view, forwards deep links to Dart over the channel
// `bothy/deep_links` (deep_link.h) and serves the clipboard of block copies over the channel
// `bothy/clipboard` (rich_clipboard.h), passkeys over Windows Hello over the channel
// `bothy/webauthn` (webauthn_bridge.h) and the window in the notification area over the
// channels `bothy/desktop_window` and `bothy/tray` (desktop_shell.h) with its panel
// (tray_panel.h).
class FlutterWindow : public Win32Window {
 public:
  // Creates a new FlutterWindow hosting a Flutter view running |project|; |link| is the deep
  // link the app was started with, kept until Dart asks for it. With |hidden| the window stays
  // hidden until Dart or a second start shows it (start_hidden.h).
  FlutterWindow(const flutter::DartProject& project,
                std::optional<std::string> link, bool hidden);
  virtual ~FlutterWindow();

 protected:
  // Win32Window:
  bool OnCreate() override;
  void OnDestroy() override;
  LRESULT MessageHandler(HWND window, UINT const message, WPARAM const wparam,
                         LPARAM const lparam) noexcept override;

 private:
  // The project to run.
  flutter::DartProject project_;
  const bool hidden_;

  // The Flutter instance hosted by this window.
  std::unique_ptr<flutter::FlutterViewController> flutter_controller_;

  // The channel of the deep links and the links Dart has not taken yet.
  std::unique_ptr<flutter::MethodChannel<flutter::EncodableValue>> deep_links_;
  std::vector<std::string> pending_links_;

  // The channel of the clipboard of block copies.
  std::unique_ptr<flutter::MethodChannel<flutter::EncodableValue>> clipboard_;

  // The channel of passkeys over Windows Hello.
  std::unique_ptr<flutter::MethodChannel<flutter::EncodableValue>> webauthn_;

  // The window and its icon in the notification area.
  std::unique_ptr<DesktopShell> desktop_;

  // The panel of that icon.
  std::unique_ptr<TrayPanel> tray_panel_;
};

#endif  // RUNNER_FLUTTER_WINDOW_H_
