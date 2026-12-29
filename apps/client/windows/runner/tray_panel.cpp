// SPDX-License-Identifier: Apache-2.0
#include "tray_panel.h"

#include <flutter/standard_method_codec.h>
#include <flutter_windows.h>
#include <shellapi.h>

#include <optional>
#include <string>
#include <variant>

#include "desktop_shell.h"
#include "tray_panel_place.h"

namespace {

using flutter::EncodableValue;

constexpr const char kChannel[] = "bothy/tray_panel";
constexpr const wchar_t kClass[] = L"BOTHY_TRAY_PANEL";

// Logical pixels.
constexpr double kWidth = 460;
constexpr double kMargin = 8;

// The click on the icon that closed the panel does not open it again.
constexpr ULONGLONG kReopenMs = 300;

}  // namespace

TrayPanel::TrayPanel(flutter::BinaryMessenger* main_messenger, HWND main_window)
    : main_window_(main_window) {
  main_channel_ = std::make_unique<Channel>(main_messenger, kChannel,
                                            &flutter::StandardMethodCodec::GetInstance());
  main_channel_->SetMethodCallHandler(
      [this](const flutter::MethodCall<EncodableValue>& call,
             std::unique_ptr<flutter::MethodResult<EncodableValue>> result) {
        const std::string& method = call.method_name();
        if (method == "open") {
          view_ = call.arguments() ? *call.arguments() : EncodableValue();
          Open();
        } else if (method == "update") {
          view_ = call.arguments() ? *call.arguments() : EncodableValue();
          SendView();
        } else if (method == "close") {
          Hide();
        } else if (method == "destroy") {
          Destroy();
        } else {
          result->NotImplemented();
          return;
        }
        result->Success();
      });
}

TrayPanel::~TrayPanel() {
  Destroy();
}

void TrayPanel::Open() {
  if (closed_at_ != 0 && GetTickCount64() - closed_at_ < kReopenMs) return;
  anchor_ = IconPlace();
  if (window_ == nullptr && !Create()) {
    Destroy();
    return;
  }
  SendView();
  Place();
  ShowWindow(window_, SW_SHOW);
  // In the foreground, so a click elsewhere deactivates and closes it.
  SetForegroundWindow(window_);
  SetFocus(controller_->view()->GetNativeWindow());
}

POINT TrayPanel::IconPlace() const {
  NOTIFYICONIDENTIFIER icon{};
  icon.cbSize = sizeof(icon);
  icon.hWnd = main_window_;
  icon.uID = DesktopShell::kIconId;
  RECT area{};
  // With the keyboard the cursor is somewhere else.
  if (SUCCEEDED(Shell_NotifyIconGetRect(&icon, &area))) {
    return {area.left + (area.right - area.left) / 2, area.top + (area.bottom - area.top) / 2};
  }
  POINT cursor{};
  GetCursorPos(&cursor);
  return cursor;
}

bool TrayPanel::Create() {
  WNDCLASSW window_class{};
  window_class.hCursor = LoadCursor(nullptr, IDC_ARROW);
  window_class.lpszClassName = kClass;
  window_class.hInstance = GetModuleHandle(nullptr);
  window_class.lpfnWndProc = TrayPanel::WindowProc;
  // Fails when the class exists from an earlier panel, which is fine.
  RegisterClassW(&window_class);
  window_ = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_TOPMOST, kClass, L"", WS_POPUP | WS_BORDER,
                            anchor_.x, anchor_.y, static_cast<int>(kWidth),
                            static_cast<int>(height_), nullptr, nullptr, GetModuleHandle(nullptr),
                            this);
  if (window_ == nullptr) return false;
  flutter::DartProject project(L"data");
  project.set_dart_entrypoint("trayPanelMain");
  RECT area{};
  GetClientRect(window_, &area);
  controller_ = std::make_unique<flutter::FlutterViewController>(
      area.right - area.left, area.bottom - area.top, project);
  if (!controller_->engine() || !controller_->view()) return false;
  panel_channel_ = std::make_unique<Channel>(controller_->engine()->messenger(), kChannel,
                                             &flutter::StandardMethodCodec::GetInstance());
  panel_channel_->SetMethodCallHandler(
      [this](const flutter::MethodCall<EncodableValue>& call,
             std::unique_ptr<flutter::MethodResult<EncodableValue>> result) {
        const std::string& method = call.method_name();
        if (method == "ready") {
          result->Success(view_);
          return;
        }
        if (method == "action") {
          main_channel_->InvokeMethod(
              "action", std::make_unique<EncodableValue>(call.arguments() ? *call.arguments()
                                                                          : EncodableValue()));
        } else if (method == "height") {
          const auto* height = call.arguments() ? std::get_if<double>(call.arguments()) : nullptr;
          if (height != nullptr) {
            height_ = *height;
            Place();
          }
        } else if (method == "close") {
          Hide();
        } else {
          result->NotImplemented();
          return;
        }
        result->Success();
      });
  SetParent(controller_->view()->GetNativeWindow(), window_);
  ShowWindow(controller_->view()->GetNativeWindow(), SW_SHOW);
  return true;
}

void TrayPanel::Hide() {
  if (window_ == nullptr || !IsWindowVisible(window_)) return;
  closed_at_ = GetTickCount64();
  ShowWindow(window_, SW_HIDE);
  main_channel_->InvokeMethod("closed", std::make_unique<EncodableValue>());
}

void TrayPanel::Destroy() {
  panel_channel_ = nullptr;
  controller_ = nullptr;
  if (window_ != nullptr) {
    HWND window = window_;
    window_ = nullptr;
    DestroyWindow(window);
  }
  view_ = EncodableValue();
}

void TrayPanel::Place() {
  if (window_ == nullptr) return;
  HMONITOR monitor = MonitorFromPoint(anchor_, MONITOR_DEFAULTTONEAREST);
  MONITORINFO info{};
  info.cbSize = sizeof(info);
  if (!GetMonitorInfoW(monitor, &info)) return;
  const double scale = FlutterDesktopGetDpiForMonitor(monitor) / 96.0;
  const RECT& work = info.rcWork;
  const tray_panel_place::Rect place = tray_panel_place::Place(
      anchor_.x, anchor_.y, {work.left, work.top, work.right, work.bottom},
      static_cast<int>(kWidth * scale), static_cast<int>(height_ * scale),
      static_cast<int>(kMargin * scale));
  SetWindowPos(window_, HWND_TOPMOST, place.left, place.top, place.right - place.left,
               place.bottom - place.top, SWP_NOACTIVATE);
}

void TrayPanel::SendView() {
  if (panel_channel_) {
    panel_channel_->InvokeMethod("view", std::make_unique<EncodableValue>(view_));
  }
}

LRESULT CALLBACK TrayPanel::WindowProc(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
  if (message == WM_NCCREATE) {
    const auto* create = reinterpret_cast<CREATESTRUCTW*>(lparam);
    SetWindowLongPtrW(window, GWLP_USERDATA,
                      reinterpret_cast<LONG_PTR>(create->lpCreateParams));
  } else if (auto* panel = reinterpret_cast<TrayPanel*>(GetWindowLongPtrW(window, GWLP_USERDATA))) {
    return panel->HandleMessage(window, message, wparam, lparam);
  }
  return DefWindowProcW(window, message, wparam, lparam);
}

LRESULT TrayPanel::HandleMessage(HWND window, UINT message, WPARAM wparam, LPARAM lparam) {
  // Not while the window ends: the controller is gone then.
  if (window == window_ && controller_) {
    if (std::optional<LRESULT> result =
            controller_->HandleTopLevelWindowProc(window, message, wparam, lparam)) {
      return *result;
    }
    switch (message) {
      case WM_ACTIVATE:
        if (LOWORD(wparam) == WA_INACTIVE) Hide();
        return 0;
      case WM_SIZE: {
        RECT area{};
        GetClientRect(window, &area);
        MoveWindow(controller_->view()->GetNativeWindow(), 0, 0, area.right - area.left,
                   area.bottom - area.top, TRUE);
        return 0;
      }
      case WM_CLOSE:
        Hide();
        return 0;
    }
  }
  return DefWindowProcW(window, message, wparam, lparam);
}
