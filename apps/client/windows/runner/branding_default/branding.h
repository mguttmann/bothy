// SPDX-License-Identifier: Apache-2.0
// Neutral default of branding.example.yaml (tool/branding_defines.dart --check); a build takes build/branding/ when the tool wrote it.
#ifndef RUNNER_BRANDING_H_
#define RUNNER_BRANDING_H_

// The resource compiler of Runner.rc knows macros only.
#define BRANDING_APP_NAME "ExampleChat"  // NOSONAR
#define BRANDING_APP_NAME_W L"ExampleChat"
#define BRANDING_URL_SCHEME "chat-example"
#define BRANDING_URL_SCHEME_W L"chat-example"

#endif  // RUNNER_BRANDING_H_
