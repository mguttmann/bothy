// SPDX-License-Identifier: Apache-2.0
// The start without a window (start_hidden.h, CA-25).
#include "../start_hidden.h"

#include <cstdio>

int main() {
  using start_hidden::Wanted;
  const bool ok = Wanted({"--start-hidden"}, false) && !Wanted({}, false) &&
                  !Wanted({"--start-hidden"}, true) && !Wanted({"--start-hidden-x"}, false);
  if (!ok) std::fprintf(stderr, "start_hidden: wrong answer\n");
  return ok ? 0 : 1;
}
