// SPDX-License-Identifier: Apache-2.0

// The Authenticode signer of src/win32/signature.cpp against real files of the running Windows
// (FIX-CU-HELPER-CRASH): most programs that ship with Windows are signed only through a system
// catalog, and the signer of such a program must come back without a crash of the helper.

#include <windows.h>

#include <fstream>
#include <string>

#include "../src/win32/win32.hpp"
#include "check.hpp"

using bothy::helper::win32::signature_verifies;
using bothy::helper::win32::signer_subject;

namespace {

std::wstring system_file(const wchar_t* name) {
  wchar_t dir[MAX_PATH];
  UINT n = GetSystemDirectoryW(dir, MAX_PATH);
  return std::wstring(dir, n) + L"\\" + name;
}

}  // namespace

// cmd.exe carries no embedded signature: Windows signs it through a catalog (the frontmost app of
// the crash was the Start menu, StartMenuExperienceHost.exe, signed the same way).
CHECK_TEST(win32_signer_of_catalog_signed_system_file) {
  std::wstring path = system_file(L"cmd.exe");
  REQUIRE(signature_verifies(path));
  CHECK_EQ(signer_subject(path), std::string("Microsoft Windows"));
}

CHECK_TEST(win32_signer_of_unsigned_file_is_empty) {
  wchar_t dir[MAX_PATH];
  REQUIRE(GetTempPathW(MAX_PATH, dir) != 0);
  std::wstring path = std::wstring(dir) + L"bothy-signature-test.exe";
  { std::ofstream(path.c_str(), std::ios::binary) << "MZ not a program"; }
  CHECK(!signature_verifies(path));
  CHECK_EQ(signer_subject(path), std::string());
  DeleteFileW(path.c_str());
}

// An embedded signature takes the same path; MpSigStub.exe of Microsoft Defender carries one on
// Windows 10 and 11 and on the CI runners. Without it the case has nothing to check.
CHECK_TEST(win32_signer_of_embedded_signature) {
  std::wstring path = system_file(L"MpSigStub.exe");
  if (GetFileAttributesW(path.c_str()) == INVALID_FILE_ATTRIBUTES) return;
  REQUIRE(signature_verifies(path));
  CHECK_EQ(signer_subject(path), std::string("Microsoft Corporation"));
}
