"""An attestation must name the image its own workflow pushed.

`actions/attest-build-provenance` with `push-to-registry: true` writes the
attestation into the GHCR repository named by `subject-name`, looked up by the
digest. Name a repository that does not hold the digest and the registry
answers 404 for a manifest that exists one repository away:

    OCIError: Error uploading artifact to container registry
    Error: Error fetching https://ghcr.io/v2/<owner>/echomuse-controller/
    manifests/sha256:... - expected 200, received 404

**That failed every controller image build from 2026-10-06 to 2026-12-29**, so
no controller release could be cut for twelve weeks while 2.79.0-fx.1 sat in
the changelog complete and unpublished. The image was built and pushed
correctly every time; only the step after it was wrong.

The attestation step did not exist on this fork before the 2026-09-28 upstream
sync — the last green build has no attest step at all. The sync brought
upstream's step in carrying upstream's image name, next to a `tags:` line this
fork had renamed to `revoice-controller` long before. Nothing failed in
between because nothing exercised it until the next build, which is the same
shape as the release tag guard in test_release_tag_guard.py: an upstream
change that only fails at the moment it finally matters.

Two properties are checked, and the second is the one that would have caught
the smaller half of the same bug. The subject must be the image the workflow
pushes, and the owner must be the LOWERCASED one rather than
`github.repository_owner`, which is the account's DISPLAY spelling
(`FelixTechgiti`) — the exact hazard the comment above the lowercasing step
describes.

**Lowercased, not "from one named step".** This asserted
`steps.owner.outputs.lc` literally until 2026-12-30, when the value had to
become a job output: `publish` was reading a step defined in `build`, which
resolves to the empty string, and the image name came out
`ghcr.io//revoice-controller`. Pinning the MECHANISM made the guard go red
for the fix. What matters is that the owner is folded to lower case
somewhere; that it is folded exactly once, and in a place every job that
needs it can see, is
`test_workflow_pins.test_no_job_reads_a_step_output_from_another_job`.
"""

import re
from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"

# Every workflow here pushes to one image repository, named in `tags:` or in
# docker/metadata-action's `images:`.
PUSHERS = ("controller-build.yml", "controller-release.yml")

# The value carries spaces inside `${{ ... }}`, so it is the rest of the line.
_SUBJECT = re.compile(r"^\s*subject-name:\s*(.+?)\s*$", re.M)
_IMAGE = re.compile(r"ghcr\.io/\$\{\{\s*([^}]+?)\s*\}\}/([A-Za-z0-9._-]+)")


def _text(workflow: str) -> str:
    path = WORKFLOWS / workflow
    assert path.exists(), f"{workflow} is gone — update PUSHERS rather than this test."
    return path.read_text()


def _pushed_images(text: str) -> set[tuple[str, str]]:
    """(owner expression, repository) for every image the workflow pushes."""
    found = set()
    for line in text.splitlines():
        stripped = line.strip()
        # `outputs:` is buildx's push-by-digest form, which is how the
        # per-architecture build publishes — without it this reads a
        # workflow that pushes an image as one that pushes none, and
        # "pushes nothing" is indistinguishable from "attests the right
        # thing" to every assertion below.
        if not stripped.startswith(("tags:", "images:", "src=", "BASE=",
                                    "outputs:", "repo=")):
            continue
        found.update(_IMAGE.findall(stripped))
    return found


@pytest.mark.parametrize("workflow", PUSHERS)
def test_the_attestation_names_the_image_that_was_pushed(workflow: str) -> None:
    text = _text(workflow)
    subjects = _SUBJECT.findall(text)
    assert subjects, (
        f"{workflow} attests nothing. The pipeline-hygiene rule in CLAUDE.md "
        "wants build provenance on the controller image; removing it is a "
        "deliberate change, not a refactor."
    )
    pushed = _pushed_images(text)
    assert pushed, f"{workflow} pushes no ghcr.io image this test can read."
    repos = {repo for _, repo in pushed}

    for subject in subjects:
        match = _IMAGE.fullmatch(subject)
        assert match, (
            f"{workflow}: subject-name {subject!r} is not a "
            "ghcr.io/${{ <owner> }}/<repo> expression this test can compare."
        )
        _, repo = match.groups()
        assert repo in repos, (
            f"{workflow}: the attestation names {repo!r} but this workflow "
            f"pushes {sorted(repos)}. The registry answers 404 for a digest "
            "it does not hold, after every layer has been built."
        )


@pytest.mark.parametrize("workflow", PUSHERS)
def test_the_attestation_takes_the_owner_from_the_lowercasing_step(workflow: str) -> None:
    text = _text(workflow)
    subjects = _SUBJECT.findall(text)
    assert subjects, f"{workflow} attests nothing — see the test above."
    assert "lc=$(echo \"$GITHUB_REPOSITORY_OWNER\"" in text, (
        f"{workflow} no longer lowercases the owner. GHCR repository names "
        "must be lowercase and the owner is stored in its display spelling."
    )
    for subject in subjects:
        match = _IMAGE.fullmatch(subject)
        assert match, f"{workflow}: unreadable subject-name {subject!r}"
        owner = match.group(1)
        # Either shape of the same value: the step's own output where the
        # attestation sits in the job that lowercases, and the job output
        # where it does not. Anything else — above all
        # `github.repository_owner` — is the display spelling.
        ok = (owner == "steps.owner.outputs.lc"
              or re.fullmatch(r"needs\.[A-Za-z0-9_-]+\.outputs\.owner", owner))
        assert ok, (
            f"{workflow}: the attestation takes its owner from {owner!r}. "
            "github.repository_owner is the account's display spelling, which "
            "is what the lowercasing step exists to avoid."
        )
