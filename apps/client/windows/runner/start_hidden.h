// SPDX-License-Identifier: Apache-2.0
//
// The start without a window (docs/decisions.d/CA-25.md D-CA-25-12): "Start at login" writes the
// argument into the run key (lib/desktop/start_at_login.dart), and the runner then leaves the
// window hidden; the icon in the notification area opens it. Header-only, tested on the host
// (test/start_hidden_test.cpp).
#ifndef RUNNER_START_HIDDEN_H_
#define RUNNER_START_HIDDEN_H_

#include <algorithm>
#include <string>
#include <vector>

namespace start_hidden {

constexpr char kArgument[] = "--start-hidden";

// Whether |arguments| ask for a start without a window. A start with a link shows it always.
inline bool Wanted(const std::vector<std::string>& arguments, bool has_link) {
  return !has_link &&
         std::find(arguments.begin(), arguments.end(), kArgument) != arguments.end();
}

}  // namespace start_hidden

#endif  // RUNNER_START_HIDDEN_H_
