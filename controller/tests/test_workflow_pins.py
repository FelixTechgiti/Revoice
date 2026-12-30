"""
Every workflow input that can change under us is pinned (CLAUDE.md →
"Pipeline hygiene"). Actions were pinned by SHA and images by digest on
2026-09-23, but the runner label stayed `ubuntu-latest`; GitHub moved it to
26.04 in October 2026, which has no qemu-user-static, and the CPU baseline
check failed on main and on every PR until the label was pinned.
"""

import re
from pathlib import Path

WORKFLOWS = sorted((Path(__file__).resolve().parents[2] / ".github" / "workflows").glob("*.yml"))


def test_workflows_found():
    assert WORKFLOWS, "no workflows found; the guards below would pass vacuously"


def test_runner_labels_are_versioned():
    floating = []
    for wf in WORKFLOWS:
        for n, line in enumerate(wf.read_text().splitlines(), 1):
            m = re.search(r"\b(?:runs-on|runner):\s*(\S+)", line)
            if m and m.group(1).endswith("-latest"):
                floating.append(f"{wf.name}:{n}: {m.group(1)}")
    assert not floating, f"runner labels must name a release, not -latest: {floating}"


def test_actions_are_pinned_by_sha():
    unpinned = []
    for wf in WORKFLOWS:
        for n, line in enumerate(wf.read_text().splitlines(), 1):
            m = re.search(r"\buses:\s*(\S+)", line)
            if m and not m.group(1).startswith("./") and not re.search(r"@[0-9a-f]{40}$", m.group(1)):
                unpinned.append(f"{wf.name}:{n}: {m.group(1)}")
    assert not unpinned, f"actions must be pinned by commit SHA: {unpinned}"


def test_no_job_reads_a_step_output_from_another_job():
    """
    `steps.<id>.outputs.<k>` resolves within ONE job. Written in a job whose
    steps define no such id, it is not an error and not empty-looking — it is
    the empty string, substituted silently into whatever surrounds it.

    Measured on main 2026-12-30: `publish` referenced `steps.owner.outputs.lc`,
    defined in `build`, so the image name came out `ghcr.io//revoice-controller`
    and docker refused it as an invalid reference — after both architectures
    had finished building and pushing their layers. Nothing before that step
    could notice, and the only visible symptom was a name with two slashes in
    one line of a log.

    A value two jobs need is a JOB output of a job they both depend on.
    """
    import yaml

    bad = []
    for wf in WORKFLOWS:
        doc = yaml.safe_load(wf.read_text())
        for jname, job in (doc.get("jobs") or {}).items():
            if not isinstance(job, dict):
                continue
            ids = {s.get("id") for s in (job.get("steps") or [])
                   if isinstance(s, dict) and s.get("id")}
            # The job's own `outputs:` block is evaluated in the job that
            # DEFINES it, so its step references are in scope there.
            for sid in sorted(set(re.findall(
                    r"steps\.([A-Za-z0-9_-]+)\.outputs",
                    yaml.safe_dump(job, allow_unicode=True)))):
                if sid not in ids:
                    bad.append(f"{wf.name}: job '{jname}' reads "
                               f"steps.{sid}.outputs, which no step of that "
                               f"job defines — it resolves to the empty string")
    assert not bad, "\n".join(bad)
