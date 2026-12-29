// SPDX-License-Identifier: Apache-2.0
#include "desktop_shell.h"

#include <flutter/standard_method_codec.h>
#include <shellapi.h>

#include <cwchar>
#include <string>
#include <utility>
#include <variant>

#include "desktop_events.h"
#include "resource.h"

namespace {

using flutter::EncodableList;
using flutter::EncodableMap;
using flutter::EncodableValue;

// The ID of the one icon of the window in the notification area.
constexpr UINT kIconId = 1;

std::wstring Utf16(const std::string& text) {
  if (text.empty()) return std::wstring();
  const int length = MultiByteToWideChar(CP_UTF8, 0, text.data(),
                                         static_cast<int>(text.size()), nullptr, 0);
  if (length <= 0) return std::wstring();
  std::wstring out(static_cast<size_t>(length), L'\0');
  MultiByteToWideChar(CP_UTF8, 0, text.data(), static_cast<int>(text.size()), out.data(),
                      length);
  return out;
}

const EncodableValue* Field(const EncodableMap& map, const char* key) {
  auto it = map.find(EncodableValue(key));
  return it == map.end() ? nullptr : &it->second;
}

}  // namespace

DesktopShell::DesktopShell(flutter::BinaryMessenger* messenger, HWND window,
                           bool started_hidden)
    : window_(window), taskbar_created_(RegisterWindowMessageW(L"TaskbarCreated")) {
  window_channel_ = std::make_unique<flutter::MethodChannel<EncodableValue>>(
      messenger, "bothy/desktop_window", &flutter::StandardMethodCodec::GetInstance());
  window_channel_->SetMethodCallHandler(
      [this, started_hidden](const flutter::MethodCall<EncodableValue>& call,
                             std::unique_ptr<flutter::MethodResult<EncodableValue>> result) {
        const std::string& method = call.method_name();
        if (method == "start") {
          const auto* args = std::get_if<EncodableMap>(call.arguments());
          const EncodableValue* prevent = args ? Field(*args, "preventClose") : nullptr;
          prevent_close_ = prevent != nullptr && std::get_if<bool>(prevent) != nullptr &&
                           std::get<bool>(*prevent);
          minimized_ = IsIconic(window_) != 0;
          result->Success(EncodableValue(!started_hidden || IsWindowVisible(window_) != 0));
        } else if (method == "hide") {
          ShowWindow(window_, SW_HIDE);
          result->Success();
        } else if (method == "show") {
          if (IsIconic(window_)) ShowWindow(window_, SW_RESTORE);
          ShowWindow(window_, SW_SHOW);
          SetForegroundWindow(window_);
          result->Success();
        } else if (method == "destroy") {
          // The engine must not be destroyed inside its own call: answer first, end after.
          result->Success();
          PostMessage(window_, kDestroyMessage, 0, 0);
        } else {
          result->NotImplemented();
        }
      });
  tray_channel_ = std::make_unique<flutter::MethodChannel<EncodableValue>>(
      messenger, "bothy/tray", &flutter::StandardMethodCodec::GetInstance());
  tray_channel_->SetMethodCallHandler(
      [this](const flutter::MethodCall<EncodableValue>& call,
             std::unique_ptr<flutter::MethodResult<EncodableValue>> result) {
        const std::string& method = call.method_name();
        if (method == "show") {
          const auto* args = std::get_if<EncodableMap>(call.arguments());
          if (args == nullptr) {
            result->Error("tray", "tooltip and items expected");
            return;
          }
          const EncodableValue* tooltip = Field(*args, "tooltip");
          const EncodableValue* items = Field(*args, "items");
          const auto* text = tooltip ? std::get_if<std::string>(tooltip) : nullptr;
          const auto* list = items ? std::get_if<EncodableList>(items) : nullptr;
          if (text == nullptr || list == nullptr) {
            result->Error("tray", "tooltip and items expected");
            return;
          }
          std::vector<MenuEntry> menu;
          for (const EncodableValue& item : *list) {
            const auto* entry = std::get_if<EncodableMap>(&item);
            if (entry == nullptr) continue;
            const EncodableValue* key = Field(*entry, "key");
            const EncodableValue* label = Field(*entry, "label");
            const auto* k = key ? std::get_if<std::string>(key) : nullptr;
            const auto* l = label ? std::get_if<std::string>(label) : nullptr;
            menu.push_back(k && l ? MenuEntry{*k, Utf16(*l)} : MenuEntry{});
          }
          menu_ = std::move(menu);
          const EncodableValue* icon = Field(*args, "icon");
          SetIcon(icon ? std::get_if<std::vector<uint8_t>>(icon) : nullptr);
          if (!ShowIcon(Utf16(*text))) {
            result->Error("tray", "the notification area did not take the icon");
            return;
          }
          result->Success();
        } else if (method == "popUpMenu") {
          result->Success();
          PopUpMenu();
        } else if (method == "destroy") {
          RemoveIcon();
          result->Success();
        } else {
          result->NotImplemented();
        }
      });
}

DesktopShell::~DesktopShell() {
  RemoveIcon();
  SetIcon(nullptr);
}

std::optional<LRESULT> DesktopShell::HandleMessage(HWND window, UINT message, WPARAM wparam,
                                                   LPARAM lparam) {
  if (message == kTrayMessage) {
    if (const char* event = desktop_events::TrayEvent(static_cast<int64_t>(lparam))) {
      TrayEvent(event);
    }
    return 0;
  }
  if (message == kDestroyMessage) {
    RemoveIcon();
    DestroyWindow(window);
    return 0;
  }
  if (taskbar_created_ != 0 && message == taskbar_created_ && icon_added_) {
    // Explorer started again and lost the icon: add it once more.
    icon_added_ = false;
    ShowIcon(tooltip_);
    return std::nullopt;
  }
  if (message == WM_CLOSE && prevent_close_) {
    WindowEvent("close");
    return 0;
  }
  if (const char* event =
          desktop_events::WindowEvent(message, static_cast<uint64_t>(wparam), minimized_)) {
    WindowEvent(event);
  }
  return std::nullopt;
}

void DesktopShell::WindowEvent(const char* name) {
  if (window_channel_) {
    window_channel_->InvokeMethod("event", std::make_unique<EncodableValue>(std::string(name)));
  }
}

void DesktopShell::TrayEvent(const char* name, const std::string* key) {
  if (!tray_channel_) return;
  tray_channel_->InvokeMethod(
      name, key ? std::make_unique<EncodableValue>(*key) : std::make_unique<EncodableValue>());
}

bool DesktopShell::ShowIcon(const std::wstring& tooltip) {
  NOTIFYICONDATAW data{};
  data.cbSize = sizeof(data);
  data.hWnd = window_;
  data.uID = kIconId;
  data.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP;
  data.uCallbackMessage = kTrayMessage;
  // The small size of the runner's icon, as the notification area shows it (shared, so the
  // system frees it).
  data.hIcon = drawn_ != nullptr
                   ? drawn_
                   : static_cast<HICON>(LoadImageW(
                         GetModuleHandle(nullptr), MAKEINTRESOURCEW(IDI_APP_ICON), IMAGE_ICON,
                         GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_SHARED));
  wcsncpy_s(data.szTip, tooltip.c_str(), _TRUNCATE);
  tooltip_ = tooltip;
  if (icon_added_ && Shell_NotifyIconW(NIM_MODIFY, &data)) return true;
  icon_added_ = Shell_NotifyIconW(NIM_ADD, &data) != FALSE;
  return icon_added_;
}

void DesktopShell::SetIcon(const std::vector<uint8_t>* png) {
  // The notification area keeps its own copy of an icon, so the old one can go.
  if (drawn_ != nullptr) DestroyIcon(drawn_);
  drawn_ = nullptr;
  if (png == nullptr || png->empty()) return;
  // An icon resource may be a PNG since Windows Vista; 0x00030000 is the version of the format.
  drawn_ = CreateIconFromResourceEx(const_cast<PBYTE>(png->data()),
                                    static_cast<DWORD>(png->size()), TRUE, 0x00030000,
                                    GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON),
                                    LR_DEFAULTCOLOR);
}

void DesktopShell::RemoveIcon() {
  if (!icon_added_) return;
  NOTIFYICONDATAW data{};
  data.cbSize = sizeof(data);
  data.hWnd = window_;
  data.uID = kIconId;
  Shell_NotifyIconW(NIM_DELETE, &data);
  icon_added_ = false;
}

void DesktopShell::PopUpMenu() {
  HMENU menu = CreatePopupMenu();
  if (menu == nullptr) return;
  for (UINT i = 0; i < menu_.size(); ++i) {
    if (menu_[i].key.empty()) {
      AppendMenuW(menu, MF_SEPARATOR, 0, nullptr);
    } else {
      AppendMenuW(menu, MF_STRING, desktop_events::MenuCommand(i), menu_[i].label.c_str());
    }
  }
  POINT cursor{};
  GetCursorPos(&cursor);
  // Without the window in the foreground the menu would not close on a click elsewhere.
  SetForegroundWindow(window_);
  const UINT command = static_cast<UINT>(
      TrackPopupMenu(menu, TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON, cursor.x, cursor.y,
                     0, window_, nullptr));
  PostMessage(window_, WM_NULL, 0, 0);
  DestroyMenu(menu);
  const int64_t index =
      desktop_events::MenuIndex(command, static_cast<uint32_t>(menu_.size()));
  if (index >= 0) {
    const std::string key = menu_[static_cast<size_t>(index)].key;
    TrayEvent("itemClick", &key);
  }
}
