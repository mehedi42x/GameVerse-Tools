// Developer logic for this game (C++20 SDK, ABI v1).
// Only the capabilities declared in manifest.json may be used; the host
// denies everything else. No filesystem/network/process access exists.
// Protected platform systems (default character, movement, animation,
// engine internals) are not part of this SDK and cannot be replaced.
#include "gv/sdk.hpp"

using namespace gv::sdk;

extern "C" void gv_on_start() {
  message("Welcome!");
  ui_set_hud_text("score", "0");
}

extern "C" void gv_on_update(float /*dt*/) {}

extern "C" void gv_on_collect(int /*id*/) {
  add_score(10);
}

extern "C" void gv_on_touch(int id) {
  save_set_int("last_touched", id);
}
