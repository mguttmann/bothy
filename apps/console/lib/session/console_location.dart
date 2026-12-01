// SPDX-License-Identifier: Apache-2.0

/// The place the console shows, apart from the session (issue 1680): the administration place
/// the person chose, the page the start asked for and whether the public status page is shown.
library;

import '../admin/console_route.dart';
import '../routes.dart';

/// The location state of one tab of the console. It knows no session: [ConsoleController]
/// decides which of its places the state allows and maps the state to a page.
///
/// Example:
/// ```dart
/// final at = ConsoleLocation()..start(ConsoleRoute.parse('/people'));
/// at.open(ConsoleRoute.ofPage(ConsolePage.audit), administration: true); // true
/// at.route.page; // ConsolePage.audit
/// ```
final class ConsoleLocation {
  ConsoleRoute _route = ConsoleRoute.ofPage(ConsolePage.live);
  ConsolePage? _initial;
  bool _public = false;

  /// The place of the administration the signed-in console shows (brief M6-04 Design note 1).
  ConsoleRoute get route => _route;

  /// The page the start asked for, or null on a path outside the table; shown while starting.
  ConsolePage? get initial => _initial;

  /// Whether the public status page is shown (M7-21), in any state.
  bool get public => _public;

  /// Takes the place [at] of the start's path: an administration place becomes the place to
  /// show after the login, and the public status page shows at once.
  void start(ConsoleRoute? at) {
    final requested = at?.page;
    _initial = requested;
    _public = requested == ConsolePage.publicStatus;
    if (at != null && at.page.isAdministration) _route = at;
  }

  /// Shows the place [to]; [administration] says whether the state allows an administration
  /// place (a session with a step-up). The public status page shows in any state, and any
  /// other place leaves it. Returns whether something changed.
  bool open(ConsoleRoute to, {required bool administration}) {
    if (to.page == ConsolePage.publicStatus) return showPublic();
    var changed = leavePublic();
    if (administration && to.page.isAdministration && to != _route) {
      _route = to;
      changed = true;
    }
    return changed;
  }

  /// Shows the place [to] of the administration without asking the state (the result of a
  /// link that came back by redirect).
  void replace(ConsoleRoute to) => _route = to;

  /// Shows the public status page; returns whether something changed.
  bool showPublic() {
    if (_public) return false;
    _public = true;
    return true;
  }

  /// Leaves the public status page; returns whether something changed.
  bool leavePublic() {
    if (!_public) return false;
    _public = false;
    return true;
  }

  /// Back to the first page: the next login starts there, not at a place of the person who
  /// logged out (brief M6-04, D-M6-04-3).
  void reset() => _route = ConsoleRoute.ofPage(ConsolePage.live);
}
