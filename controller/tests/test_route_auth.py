"""
Every HTTP route is authorised, and the exceptions are named here with a reason.

Two bugs of the same shape, found four weeks apart. Upstream found two GET
routes with no decorator at all — `/api/devices/{id}/oww_assets` (which opens
a shell session on the device and holds the shell lock for up to 120s) and
`/api/releases/controller`. This fork found four more on 2026-09-21, by
reaching `GET /api/devices/{id}/emos` unauthenticated through Home Assistant's
ingress while every neighbouring route answered 401; the worst of them was
`POST /api/devices/{id}/emos_reflash`, which writes a device's boot partition.

Nothing caught either, and nothing could have: a decorator is one line above a
function, and the only thing that notices a missing line is a reader who
already suspects it. Every one of those six had a correctly-decorated sibling
doing the same kind of work three functions away.

So the rule is inverted here. The routes are enumerated from `create_app`, a
route is authorised unless it appears in `PUBLIC` with a reason, and adding a
route to `PUBLIC` is the deliberate act a reviewer can see in a diff.

Read with `ast`, not regexes over the text: a regex finds the words in a
comment explaining them and passes (see source-guards-match-their-own-prose).
"""

import ast

import _sources


# Reachable with no session, each for a reason that has to survive being read
# out loud.
# A dict rather than a set, because the reason is the point: an exemption
# nobody can read out loud is how the six undecorated routes above survived.
# test_every_public_exemption_carries_a_reason holds each to one.
PUBLIC = {
    "_serve_spa":          "the login page itself",
    "_serve_dashboard":    "a static shell; every call it makes is authed",
    "_redirect_root":      "a redirect to the login page, which is public",
    "_get_setup_state":    "the login page asks whether first-run is pending",
    "_post_setup":         "gated by the one-time bootstrap token",
    "_post_login":         "how a session is obtained, so it cannot need one",
    "_post_ingress_login": "gated by em_ingressauth.decide",
    "_post_logout":        "a no-op without a session",
    # OpenID Connect sign-in — how a session is obtained, so it cannot
    # require one. tests/test_oidc_routes.py pins what each hop refuses.
    "_get_oidc_config":    "label and flags for the login page; no secrets",
    "_get_oidc_login":     "302 to the provider, sets the flow cookie",
    "_get_oidc_callback":  "needs the flow cookie AND the matching state",
    "_post_oidc_exchange": "needs a single-use code only a callback issues",
}

# WebSocket routes resolve the session INSIDE the handler, because the
# decorator's token extraction does not read the query string and a browser
# WebSocket cannot set headers. `_ws_shell` says so in its own comment.
WS_SELF_AUTH = {
    "_ws_shell": "auth.ws_resolve_session + an explicit admin check",
    "_ws_events": "auth.ws_resolve_session",
}

DECORATORS = {"require_auth", "require_admin"}


def _routes() -> dict[str, str]:
    """handler name -> path, for every app.router.add_<method>(path, handler)
    in any controller module.

    A registration this cannot read fails rather than being skipped: a route
    the guard does not see is a route nothing checks."""
    out = {}
    for module in _sources.MODULES:
        for node in ast.walk(_sources.tree(module)):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr.startswith("add_")
                    and node.func.attr != "add_static"
                    and isinstance(node.func.value, ast.Attribute)
                    and node.func.value.attr == "router"):
                continue
            where = f"{module.name}:{node.lineno}"
            assert len(node.args) == 2, f"{where}: unreadable route registration"
            handler = node.args[1]
            if isinstance(handler, ast.Attribute):     # module.handler
                handler = ast.Name(handler.attr)
            assert isinstance(handler, ast.Name), \
                f"{where}: route handler is not a plain name"
            path = node.args[0].value if isinstance(node.args[0], ast.Constant) else "?"
            out[handler.id] = path
    return out


def _functions() -> dict[str, ast.AsyncFunctionDef]:
    """Every route handler, by name, from whichever module defines it. A name
    defined twice would make the route table ambiguous, so that fails."""
    defs = {}
    for module in _sources.MODULES:
        for n in _sources.tree(module).body:
            if isinstance(n, ast.AsyncFunctionDef):
                defs.setdefault(n.name, []).append((module.name, n))
    out = {}
    for name in _routes():
        found = defs.get(name, [])
        assert len(found) <= 1, \
            f"route handler {name} is defined in {[m for m, _ in found]}"
        if found:
            out[name] = found[0][1]
    return out


def _decorators(fn) -> set[str]:
    return {d.attr for d in fn.decorator_list if isinstance(d, ast.Attribute)}


def _calls(fn, attr: str) -> bool:
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and n.func.attr == attr for n in ast.walk(fn))


def _compares_role_to_admin(fn) -> bool:
    """`user["role"] != "admin"` — written as a tree so a comment cannot pass."""
    for n in ast.walk(fn):
        if not isinstance(n, ast.Compare):
            continue
        if not isinstance(n.left, ast.Subscript):
            continue
        key = n.left.slice
        if not (isinstance(key, ast.Constant) and key.value == "role"):
            continue
        if any(isinstance(c, ast.Constant) and c.value == "admin"
               for c in n.comparators):
            return True
    return False


def test_the_route_table_was_found():
    # Guards the guard: a refactor of create_app that this parser no longer
    # understands must fail loudly, not pass on an empty table.
    routes = _routes()
    assert len(routes) > 50
    assert "_get_devices" in routes


def test_every_route_is_authenticated_or_named_public():
    fns = _functions()
    naked = []
    for name, path in sorted(_routes().items()):
        assert name in fns, f"route {path} -> {name}: handler not found"
        if name in PUBLIC or name in WS_SELF_AUTH:
            continue
        if not (_decorators(fns[name]) & DECORATORS):
            naked.append(f"{path}  ({name})")
    assert not naked, (
        "These routes have no auth.require_* decorator:\n  "
        + "\n  ".join(naked)
        + "\n\nAdd @auth.require_auth or @auth.require_admin, or add the "
          "handler to PUBLIC in this file with the reason it may be reached "
          "without a session."
    )


def test_websocket_handlers_authenticate_themselves():
    fns = _functions()
    for name in WS_SELF_AUTH:
        assert _calls(fns[name], "ws_resolve_session"), (
            f"{name} is exempt from the decorator because it resolves the "
            f"session itself, and it no longer does"
        )


def test_public_list_names_real_routes():
    # A stale entry is an exemption waiting for a new handler to inherit it.
    routes = _routes()
    assert not (set(PUBLIC) | set(WS_SELF_AUTH)) - set(routes)


def test_oww_assets_and_controller_release_need_a_session():
    fns = _functions()
    assert _decorators(fns["_get_oww_assets"]) & DECORATORS
    assert _decorators(fns["_get_controller_release"]) & DECORATORS


def test_every_public_exemption_carries_a_reason():
    for name, why in {**PUBLIC, **WS_SELF_AUTH}.items():
        assert why and len(why) > 10, f"{name} is exempt with no reason given"


def test_the_exemptions_are_all_real_routes():
    """An exemption for a handler that no longer exists is a line that reads
    as deliberate and protects nothing — and would silently cover a NEW
    handler that happened to reuse the name."""
    handlers = set(_routes())
    stale = (set(PUBLIC) | set(WS_SELF_AUTH)) - handlers
    assert not stale, f"exemptions for routes that do not exist: {sorted(stale)}"
