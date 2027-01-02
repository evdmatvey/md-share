#!/usr/bin/env python3
"""Check selected release artifacts before connecting to the production server."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote

import release_common as common


def release_info(tag):
    return json.loads(common.run("gh", "api", f"repos/{common.REPOSITORY}/releases/tags/{quote(tag, safe='')}"))


def preflight(api, web):
    if not api and not web:
        raise ValueError("Select at least one component")
    with tempfile.TemporaryDirectory() as temporary:
        for component, tag in (("api", api), ("web", web)):
            if not tag:
                continue
            if common.parse_tag(tag)[0] != component:
                raise ValueError(f"Wrong component: {tag}")
            info = release_info(tag)
            if info["draft"] or info["prerelease"]:
                raise ValueError(f"Release is not ready: {tag}")
            target = Path(temporary) / component
            target.mkdir()
            subprocess.run(["gh", "release", "download", tag, "--repo", common.REPOSITORY,
                            "--pattern", "release.json", "--dir", str(target)], check=True)
            manifest = json.loads((target / "release.json").read_text())
            if manifest.get("tag") != tag or manifest.get("component") != component:
                raise ValueError("Release manifest does not match tag")
            if component == "api":
                if not re.fullmatch(re.escape(common.IMAGE) + r"@sha256:[0-9a-f]{64}", manifest.get("image", "")):
                    raise ValueError("Invalid image reference")
                # This must also work anonymously: the VPS has no registry token.
                subprocess.run(["docker", "manifest", "inspect", manifest["image"]],
                               check=True, stdout=subprocess.DEVNULL, timeout=60)
            else:
                _, version_tuple = common.parse_tag(tag)
                archive = "mdshare-web-v" + ".".join(map(str, version_tuple)) + ".tar.gz"
                if manifest.get("archive") != archive or not re.fullmatch(r"[0-9a-f]{64}", manifest.get("sha256", "")):
                    raise ValueError("Invalid web manifest")
                names = {asset["name"] for asset in info["assets"]}
                if not {archive, "checksums.sha256"}.issubset(names):
                    raise ValueError("Missing release assets")
                subprocess.run(["gh", "release", "download", tag, "--repo", common.REPOSITORY,
                                "--pattern", archive, "--dir", str(target)], check=True)
                if hashlib.sha256((target / archive).read_bytes()).hexdigest() != manifest["sha256"]:
                    raise ValueError("Web checksum mismatch")
            print(f"Ready: {tag}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="")
    parser.add_argument("--web", default="")
    args = parser.parse_args()
    preflight(args.api, args.web)


if __name__ == "__main__":
    main()
