import re
import subprocess

TAG = re.compile(r"^(api|web)/v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
REPOSITORY = "evdmatvey/md-share"
IMAGE = "ghcr.io/evdmatvey/md-share-api"


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def parse_tag(tag):
    match = TAG.fullmatch(tag)
    if not match:
        raise ValueError("Expected api/vX.Y.Z or web/vX.Y.Z (stable versions only)")
    return match[1], tuple(map(int, match.groups()[1:]))


def previous_tag(tag):
    component, version = parse_tag(tag)
    candidates = []
    for candidate in run("git", "tag", "--merged", f"{tag}^{{commit}}").splitlines():
        if TAG.fullmatch(candidate):
            candidate_component, candidate_version = parse_tag(candidate)
            if candidate_component == component and candidate_version < version:
                candidates.append((candidate_version, candidate))
    return max(candidates)[1] if candidates else None
