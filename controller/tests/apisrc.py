"""
Extracting one function's source out of the controller, for tests that cannot
import it.

Seit dem Upstream-Sync vom 2026-12-29 ist das nicht mehr eine Datei: upstream
hat em_api.py von 9250 auf 300 Zeilen in 58 Module zerlegt. Die Helfer hier
suchen deshalb ueber alle `em_*.py`, statt einen Dateinamen festzuschreiben —
ein Waechter, der nach einem Umzug die falsche Datei liest, findet nichts und
meldet das als bestanden, was schlimmer ist als ein roter Test.

em_api pulls in aiohttp and the whole controller stack, so a test that wants
to exercise one function executes its SOURCE in a stub namespace instead —
which keeps what runs the code that actually ships, rather than a
reimplementation of it that can quietly diverge.

Shared rather than copied into each test file, because two copies of an
extractor is the same drift the extractor itself was fixed for.
"""

from pathlib import Path
from pathlib import Path as pathlib_Path

CONTROLLER = Path(__file__).resolve().parents[1]


def extract(name: str) -> str:
    """
    The source of one top-level function in em_api.py.

    It stops at the first line back at column 0, NOT at the next `def`, and
    the difference is not cosmetic. Stopping at the next def swallows
    everything between the two — comments, module constants, annotated
    globals — and then exec()s it in a namespace that has none of em_api's
    imports. A `_thing: Optional[str] = None` added between two functions
    therefore broke a test about the release poll interval with
    `NameError: Optional`, naming neither the line nor the file that caused
    it.
    """
    src = _module_holding(f"def {name}")
    start = src.index(f"def {name}")
    if src[max(0, start - 6):start] == "async ":
        start -= 6                       # keep the async keyword
    lines = src[start:].splitlines(keepends=True)
    out = [lines[0]]
    for line in lines[1:]:
        # Blank lines and anything indented belong to the function; a
        # non-empty line starting at column 0 is the next thing in the file.
        if line.strip() and not line[0].isspace():
            break
        out.append(line)
    return "".join(out)


def _modules() -> list[pathlib_Path]:
    """Every controller module, em_api first so a name it still owns wins."""
    api = CONTROLLER / "em_api.py"
    rest = sorted(q for q in CONTROLLER.glob("em_*.py") if q != api)
    return ([api] if api.exists() else []) + rest


def _module_holding(needle: str) -> str:
    for q in _modules():
        text = q.read_text()
        if needle in text:
            return text
    raise AssertionError(
        f"{needle!r} is in no controller module — it was renamed or removed, "
        f"and a guard looking for it would otherwise pass by finding nothing"
    )


def source() -> str:
    """Every controller module's source, concatenated.

    For guards that ask "does the controller do X anywhere", which used to
    mean "does em_api.py do X".
    """
    return "\n".join(q.read_text() for q in _modules())


def holding(needle: str) -> str:
    """The source of the module that contains `needle`."""
    return _module_holding(needle)
