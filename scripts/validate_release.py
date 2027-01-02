#!/usr/bin/env python3
"""Validate a component release and print GitHub Actions outputs."""

import argparse
import json
import subprocess

import release_common as common


def validate(tag):
    component, version = common.parse_tag(tag)
    subprocess.run(["git", "merge-base", "--is-ancestor", f"{tag}^{{commit}}", "origin/main"], check=True)
    releases = json.loads(common.run("gh", "api", "--paginate", "--slurp", f"repos/{common.REPOSITORY}/releases?per_page=100"))
    if any(item["tag_name"] == tag for page in releases for item in page):
        raise ValueError(f"Release {tag} already exists; create a new version instead")
    previous = common.previous_tag(tag)
    if previous and common.run("git", "rev-parse", f"{previous}^{{commit}}") == common.run("git", "rev-parse", f"{tag}^{{commit}}"):
        raise ValueError("Previous release points to the same commit")
    return component, ".".join(map(str, version))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    args = parser.parse_args()
    component, version = validate(args.tag)
    commit = common.run("git", "rev-parse", f"{args.tag}^{{commit}}")
    print(f"component={component}\nversion={version}\nimage={common.IMAGE}\ncommit={commit}")


if __name__ == "__main__":
    main()
