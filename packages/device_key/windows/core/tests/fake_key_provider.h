// SPDX-License-Identifier: Apache-2.0

#ifndef DEVICE_KEY_CORE_TESTS_FAKE_KEY_PROVIDER_H_
#define DEVICE_KEY_CORE_TESTS_FAKE_KEY_PROVIDER_H_

#include <map>
#include <set>
#include <string>
#include <vector>

#include "cng_key_provider.h"

namespace device_key::testing {

/// What the fake makes of the Platform Crypto Provider.
enum class PlatformMode {
  /// Passes every call to the real provider (a host with or without a TPM).
  kReal,
  /// The platform provider cannot be opened, as on a machine without TPM 2.0.
  kMissing,
  /// The platform provider opens but `NCryptIsAlgSupported(ECDSA_P256)` is `NTE_NOT_SUPPORTED`.
  /// The handle is a real software provider handle, so a create on it would land there; the store
  /// must not create a key on it.
  kWithoutP256,
  /// A TPM on a host without one: the platform provider opens, supports P-256 and holds keys, all
  /// through handles of the real software provider, but `NCryptDeleteKey` with any flag on its
  /// keys is `NTE_BAD_FLAGS`, as the real Platform Crypto Provider answers.
  kSimulated,
};

/// A KeyProvider that wraps CngKeyProvider: it hides or degrades the TPM, records the calls and
/// can fail SignHash, while every key still comes from a real Windows provider (Design note 2).
class FakeKeyProvider : public KeyProvider {
 public:
  /// Creates a fake with [mode] for the platform provider.
  explicit FakeKeyProvider(PlatformMode mode = PlatformMode::kReal) : mode_(mode) {}

  /// The kinds CreatePersistedKey was called for, in order.
  std::vector<ProviderKind> creates;
  /// The flags of every SignHash call, in order.
  std::vector<DWORD> sign_flags;
  /// When not 0, SignHash returns this status instead of signing.
  SECURITY_STATUS sign_failure = 0;
  /// When not 0, the next SignHash returns this status instead of signing, the ones after it
  /// sign again: a handle that stopped working.
  SECURITY_STATUS sign_failure_once = 0;
  /// How often OpenKey was called.
  int key_opens = 0;
  /// The flags of every DeleteKey call, in order.
  std::vector<DWORD> delete_flags;
  /// When not 0, DeleteKey returns this status and deletes nothing.
  SECURITY_STATUS delete_failure = 0;
  /// When true, the platform provider does not open, as while a TPM is not ready after a boot.
  bool platform_not_ready = false;
  /// When not 0, ExportKey returns this status instead of exporting.
  SECURITY_STATUS export_failure = 0;

  SECURITY_STATUS OpenProvider(ProviderKind kind, NcryptHandle* provider) override {
    if (kind == ProviderKind::kPlatform && mode_ == PlatformMode::kMissing) {
      return NTE_PROV_DLL_NOT_FOUND;
    }
    if (kind == ProviderKind::kPlatform && platform_not_ready) return NTE_DEVICE_NOT_READY;
    ProviderKind real = kind;
    if (kind == ProviderKind::kPlatform &&
        (mode_ == PlatformMode::kWithoutP256 || mode_ == PlatformMode::kSimulated)) {
      real = ProviderKind::kSoftware;
    }
    SECURITY_STATUS status = real_.OpenProvider(real, provider);
    if (status == ERROR_SUCCESS) kinds_[provider->get()] = kind;
    return status;
  }

  SECURITY_STATUS IsAlgSupported(NCRYPT_PROV_HANDLE provider, LPCWSTR algorithm) override {
    if (mode_ == PlatformMode::kWithoutP256 && KindOf(provider) == ProviderKind::kPlatform) {
      return NTE_NOT_SUPPORTED;
    }
    return real_.IsAlgSupported(provider, algorithm);
  }

  SECURITY_STATUS CreatePersistedKey(NCRYPT_PROV_HANDLE provider, LPCWSTR algorithm,
                                     LPCWSTR name, NcryptHandle* key) override {
    creates.push_back(KindOf(provider));
    SECURITY_STATUS status = real_.CreatePersistedKey(provider, algorithm, name, key);
    if (status == ERROR_SUCCESS) {
      kinds_[key->get()] = KindOf(provider);
      if (KindOf(provider) == ProviderKind::kPlatform) platform_names_.insert(name);
    }
    return status;
  }

  SECURITY_STATUS SetDwordProperty(NCRYPT_HANDLE object, LPCWSTR property,
                                   DWORD value) override {
    return real_.SetDwordProperty(object, property, value);
  }

  SECURITY_STATUS GetDwordProperty(NCRYPT_HANDLE object, LPCWSTR property,
                                   DWORD* value) override {
    return real_.GetDwordProperty(object, property, value);
  }

  SECURITY_STATUS FinalizeKey(NCRYPT_KEY_HANDLE key) override { return real_.FinalizeKey(key); }

  SECURITY_STATUS OpenKey(NCRYPT_PROV_HANDLE provider, LPCWSTR name, NcryptHandle* key) override {
    ++key_opens;
    if (mode_ == PlatformMode::kWithoutP256 && KindOf(provider) == ProviderKind::kPlatform) {
      // The simulated TPM holds no keys; its handle must not reach the software keys.
      return NTE_BAD_KEYSET;
    }
    if (mode_ == PlatformMode::kSimulated &&
        (KindOf(provider) == ProviderKind::kPlatform) != (platform_names_.count(name) != 0)) {
      // Both providers share the real key storage here; each finds only its own keys.
      return NTE_BAD_KEYSET;
    }
    SECURITY_STATUS status = real_.OpenKey(provider, name, key);
    if (status == ERROR_SUCCESS) kinds_[key->get()] = KindOf(provider);
    return status;
  }

  SECURITY_STATUS ExportKey(NCRYPT_KEY_HANDLE key, LPCWSTR blob_type, Bytes* blob) override {
    if (export_failure != 0) return export_failure;
    return real_.ExportKey(key, blob_type, blob);
  }

  SECURITY_STATUS SignHash(NCRYPT_KEY_HANDLE key, const Bytes& hash, DWORD flags,
                           Bytes* signature) override {
    sign_flags.push_back(flags);
    if (sign_failure_once != 0) {
      SECURITY_STATUS once = sign_failure_once;
      sign_failure_once = 0;
      return once;
    }
    if (sign_failure != 0) return sign_failure;
    return real_.SignHash(key, hash, flags, signature);
  }

  SECURITY_STATUS DeleteKey(NcryptHandle* key, DWORD flags) override {
    delete_flags.push_back(flags);
    if (delete_failure != 0) return delete_failure;
    if (mode_ == PlatformMode::kSimulated && KindOf(key->get()) == ProviderKind::kPlatform &&
        flags != 0) {
      return NTE_BAD_FLAGS;
    }
    return real_.DeleteKey(key, flags);
  }

  SECURITY_STATUS Sha256(const Bytes& data, Bytes* digest) override {
    return real_.Sha256(data, digest);
  }

 private:
  /// The provider of a provider or key handle.
  ProviderKind KindOf(NCRYPT_HANDLE handle) const {
    auto it = kinds_.find(handle);
    return it == kinds_.end() ? ProviderKind::kSoftware : it->second;
  }

  PlatformMode mode_;
  CngKeyProvider real_;
  std::map<NCRYPT_HANDLE, ProviderKind> kinds_;
  /// The names of the keys created on the platform provider.
  std::set<std::wstring> platform_names_;
};

}  // namespace device_key::testing

#endif  // DEVICE_KEY_CORE_TESTS_FAKE_KEY_PROVIDER_H_
