// SPDX-License-Identifier: Apache-2.0
#ifndef RUNNER_TRAY_PANEL_H_
#define RUNNER_TRAY_PANEL_H_

#include <flutter/binary_messenger.h>
#include <flutter/dart_project.h>
#include <flutter/encodable_value.h>
#include <flutter/flutter_view_controller.h>
#include <flutter/method_channel.h>
#include <windows.h>

#include <memory>

// The panel of the notification area icon (docs/decisions.d/CA-25.md D-CA-25-3): a small window
// with a second Flutter engine that runs `trayPanelMain`.
//
// It only passes values on over the channel `bothy/tray_panel` of both engines. The main app
// calls `open` and `update` with the view, `close` and `destroy`, and gets `action` with what the
// person pressed and `closed`. The panel asks once for the view with `ready`, gets every later
// one as `view`, and calls `action`, `height` and `close`. A click elsewhere closes it.
class TrayPanel {
 public:
  // |main_window| owns the icon in the notification area.
  TrayPanel(flutter::BinaryMessenger* main_messenger, HWND main_window);
  ~TrayPanel();

  TrayPanel(const TrayPanel&) = delete;
  TrayPanel& operator=(const TrayPanel&) = delete;

 private:
  using Channel = flutter::MethodChannel<flutter::EncodableValue>;

  static LRESULT CALLBACK WindowProc(HWND window, UINT message, WPARAM wparam, LPARAM lparam);

  LRESULT HandleMessage(HWND window, UINT message, WPARAM wparam, LPARAM lparam);
  void Open();
  bool Create();
  void Hide();
  void Destroy();
  // The middle of the icon, or the cursor when the system does not name its place.
  POINT IconPlace() const;
  // Moves the window to its place next to |anchor_| with the height of the content.
  void Place();
  void SendView();

  std::unique_ptr<Channel> main_channel_;
  std::unique_ptr<Channel> panel_channel_;
  std::unique_ptr<flutter::FlutterViewController> controller_;
  flutter::EncodableValue view_;
  HWND main_window_;
  HWND window_ = nullptr;
  POINT anchor_{};
  double height_ = 320;
  ULONGLONG closed_at_ = 0;
};

#endif  // RUNNER_TRAY_PANEL_H_
