"""
`em_tasks.spawn(coro, name=...)` — the name is keyword-only, and a positional
one raises at the CALL.

Two of these survived the upstream sync of 2026-12-29 as conflict artefacts:
`spawn(self._run_announce(...), "announcement")` and the ring-effect one
beside it. Both are inside `handle_message`, so the TypeError was caught by
the satellite's own handler and logged — every HA-initiated announcement
died with "spawn() takes 1 positional argument but 2 were given" and HA sat
blocked on an AnnounceFinished that was never coming, while the controller
carried on looking healthy.

Nothing else would have caught it. The suite cannot import em_esphome, both
call sites are behind an `isinstance(msg, …)` branch no unit test reaches,
and the scenario that does reach one only exists for announcements — the
ring effect had no cover at all.

An AST check rather than a grep: `spawn(` appears in prose above both sites,
and a guard that reads the comment explaining a rule passes whatever the
code does.
"""

import ast

import _sources


def test_every_spawn_passes_its_name_as_a_keyword():
    offenders = []
    for path in _sources.MODULES:
        for node in ast.walk(_sources.tree(path)):
            if not (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "spawn"):
                continue
            if len(node.args) > 1:
                offenders.append(f"{path.name}:{node.lineno}")
    assert not offenders, (
        "em_tasks.spawn takes the coroutine positionally and nothing else; "
        "these pass a second positional argument and raise at the call: "
        f"{offenders}"
    )


def test_the_guard_is_looking_at_real_calls():
    """A net that catches nothing looks identical to a net over nothing."""
    found = 0
    for path in _sources.MODULES:
        for node in ast.walk(_sources.tree(path)):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "spawn"
                    and len(node.args) == 1):
                found += 1
    assert found > 20, f"only {found} spawn calls found — has it been renamed?"
