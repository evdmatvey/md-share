#!/usr/bin/env python3
"""Publish a component's build artifacts and release notes to GitHub Releases."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

import release_common as common
from release_notes import notes
from validate_release import validate


def publish(tag):
    component, version = validate(tag)
    commit = common.run("git", "rev-parse", f"{tag}^{{commit}}")
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        body = notes(tag) + f"\n### Сборка\n\n- Коммит: `{commit}`\n"
        manifest = {"component": component, "tag": tag, "commit": commit}
        if component == "api":
            digest = os.environ.get("IMAGE_DIGEST", "")
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                raise ValueError("Missing or invalid image digest")
            manifest["image"] = f"{common.IMAGE}@{digest}"
            body += f"- Образ: `{common.IMAGE}:{version}`\n- Digest: `{digest}`\n"
        else:
            archive = directory / f"mdshare-web-v{version}.tar.gz"
            with tarfile.open(archive, "w:gz") as output:
                for path in sorted(Path("apps/web/dist").rglob("*")):
                    if path.is_symlink():
                        raise ValueError("Web build must not contain symlinks")
                    if path.is_file():
                        output.add(path, arcname=str(path.relative_to("apps/web/dist")), recursive=False)
            if not Path("apps/web/dist/index.html").is_file():
                raise ValueError("Missing web build")
            manifest.update(archive=archive.name, sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
            (directory / "checksums.sha256").write_text(f"{manifest['sha256']}  {archive.name}\n")
            body += f"- Сайт: https://md.evdmatvey.ru\n- Архив: `{archive.name}`\n- SHA-256: `{manifest['sha256']}`\n"
        (directory / "release.json").write_text(json.dumps(manifest, indent=2) + "\n")
        body_path = directory / "notes.md"
        body_path.write_text(body)
        # A draft prevents Deploy from selecting a release with incomplete assets.
        subprocess.run(["gh", "release", "create", tag, "--repo", common.REPOSITORY,
                        "--verify-tag", "--draft", "--latest=false", "--title", tag,
                        "--notes-file", str(body_path)], check=True)
        assets = [str(path) for path in directory.iterdir() if path.name != "notes.md"]
        subprocess.run(["gh", "release", "upload", tag, "--repo", common.REPOSITORY, *assets], check=True)
        subprocess.run(["gh", "release", "edit", tag, "--repo", common.REPOSITORY,
                        "--draft=false", "--latest=false"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    args = parser.parse_args()
    publish(args.tag)


if __name__ == "__main__":
    main()
