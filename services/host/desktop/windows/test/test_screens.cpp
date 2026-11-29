// SPDX-License-Identifier: Apache-2.0

// The monitor choice (decisions.d/FIX-CU-MONITOR.md): every case of the shared vectors
// services/host/testdata/computer/screen-vectors.json, which the Swift helper runs too.

#include <fstream>
#include <sstream>
#include <string>

#include "bothy/helper/screens.hpp"
#include "check.hpp"

using namespace bothy::helper;
using json::Value;

#ifndef SCREEN_VECTORS_PATH
#error "CMake passes SCREEN_VECTORS_PATH, the path of screen-vectors.json"
#endif

namespace {

Value load_screen_vectors() {
  std::ifstream in(SCREEN_VECTORS_PATH, std::ios::binary);
  REQUIRE(in.good());
  std::stringstream buf;
  buf << in.rdbuf();
  auto v = json::parse(buf.str());
  REQUIRE(v.has_value());
  return *v;
}

double num(const Value& o, const char* name) { return o.find(name)->as_number(); }

DesktopInfo desktop_of(const Value& d) {
  DesktopInfo out;
  for (const Value& m : d.find("monitors")->as_array())
    out.monitors.push_back(ScreenInfo{num(m, "x"), num(m, "y"), num(m, "width"), num(m, "height"), num(m, "scale")});
  out.main = static_cast<std::size_t>(d.find("main")->as_integer());
  for (const Value& w : d.find("windows")->as_array()) {
    const Value::Array& r = w.find("rect")->as_array();
    WindowInfo wi;
    wi.rect = Rect{r[0].as_number(), r[1].as_number(), r[2].as_number(), r[3].as_number()};
    wi.app.id = w.find("app")->as_string();
    wi.minimized = w.find("minimized")->as_bool();
    wi.frontmost = w.find("frontmost")->as_bool();
    out.windows.push_back(wi);
  }
  out.front_hidden = d.find("front_hidden")->as_bool();
  return out;
}

void check_overview(const std::string& name, const DesktopInfo& desktop, const Value& want) {
  Overview o = overview(desktop);
  const Value::Array& ms = want.find("monitors")->as_array();
  CHECK_EQ(o.monitors.size(), ms.size());
  for (std::size_t i = 0; i < ms.size() && i < o.monitors.size(); ++i) {
    if (o.monitors[i].screen.x != num(ms[i], "x") || o.monitors[i].screen.y != num(ms[i], "y") ||
        o.monitors[i].main != ms[i].find("main")->as_bool())
      check::fail(__FILE__, __LINE__, name + ": monitor " + std::to_string(i + 1));
  }
  const Value::Array& ws = want.find("windows")->as_array();
  CHECK_EQ(o.windows.size(), ws.size());
  for (std::size_t i = 0; i < ws.size() && i < o.windows.size(); ++i) {
    const OverviewWindow& w = o.windows[i];
    if (w.app.id != ws[i].find("app")->as_string() ||
        static_cast<std::int64_t>(w.monitor) != ws[i].find("monitor")->as_integer() ||
        std::string(front_state_name(w.state)) != ws[i].find("state")->as_string() ||
        w.frontmost != ws[i].find("frontmost")->as_bool())
      check::fail(__FILE__, __LINE__, name + ": window " + std::to_string(i));
  }
}

void check_view(const std::string& name, std::size_t step, const std::optional<View>& got, const Value& want) {
  std::string at = name + " step " + std::to_string(step);
  if (!got) {
    check::fail(__FILE__, __LINE__, at + ": no view");
    return;
  }
  if (static_cast<std::int64_t>(got->monitor) != want.find("monitor")->as_integer() ||
      static_cast<std::int64_t>(got->count) != want.find("count")->as_integer() ||
      got->main != want.find("main")->as_bool() || got->chosen != want.find("chosen")->as_bool() ||
      std::string(front_state_name(got->front)) != want.find("front")->as_string() ||
      static_cast<std::int64_t>(got->front_monitor) != want.find("front_monitor")->as_integer())
    check::fail(__FILE__, __LINE__,
                at + ": got monitor " + std::to_string(got->monitor) + " of " + std::to_string(got->count) +
                    (got->chosen ? " chosen" : " following") + ", front " + front_state_name(got->front) +
                    " on " + std::to_string(got->front_monitor));
}

}  // namespace

CHECK_TEST(screen_vectors_hold) {
  Value doc = load_screen_vectors();
  const Value::Array& cases = doc.find("cases")->as_array();
  CHECK(cases.size() >= 10);
  for (const Value& c : cases) {
    std::string name = c.find("name")->as_string();
    DesktopInfo desktop = desktop_of(*c.find("desktop"));
    if (const Value* o = c.find("overview")) check_overview(name, desktop, *o);
    ScreenChooser chooser;
    std::size_t step = 0;
    for (const Value& s : c.find("steps")->as_array()) {
      ++step;
      if (const Value* n = s.find("choose")) {
        bool ok = chooser.choose(desktop, static_cast<std::size_t>(n->as_integer()));
        if (ok != s.find("ok")->as_bool()) check::fail(__FILE__, __LINE__, name + ": choose");
      } else if (const Value* d = s.find("desktop")) {
        desktop = desktop_of(*d);
      } else if (const Value* v = s.find("view")) {
        check_view(name, step, chooser.view(desktop), *v);
      } else {
        check::fail(__FILE__, __LINE__, name + ": unknown step");
      }
    }
  }
}

CHECK_TEST(screens_overview_lists_at_most_the_bound) {
  DesktopInfo d;
  d.monitors.push_back(ScreenInfo{0, 0, 1920, 1080, 1});
  for (std::size_t i = 0; i < kMaxOverviewWindows + 5; ++i)
    d.windows.push_back(WindowInfo{Rect{static_cast<double>(i), 0, 100, 100}, AppIdentity{"app.exe", "App", ""}, false, i == 0});
  Overview o = overview(d);
  CHECK_EQ(o.windows.size(), kMaxOverviewWindows);
  CHECK(o.windows.front().frontmost);
}

CHECK_TEST(screens_no_monitor_gives_no_view) {
  ScreenChooser chooser;
  DesktopInfo d;
  CHECK(!chooser.view(d).has_value());
  CHECK(!chooser.choose(d, 1));
  CHECK(chooser.choose(d, 0));
}

CHECK_TEST(screens_reset_forgets_pin_and_last) {
  DesktopInfo d;
  d.monitors = {ScreenInfo{0, 0, 100, 100, 1}, ScreenInfo{100, 0, 100, 100, 1}};
  d.main = 0;
  ScreenChooser chooser;
  CHECK(chooser.choose(d, 2));
  CHECK_EQ(chooser.view(d)->monitor, std::size_t{2});
  chooser.reset();
  std::optional<View> v = chooser.view(d);
  CHECK_EQ(v->monitor, std::size_t{1});
  CHECK(!v->chosen);
}
