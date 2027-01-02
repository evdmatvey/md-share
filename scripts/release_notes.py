#!/usr/bin/env python3
"""Generate component release notes from commits between component tags."""

import argparse

import release_common as common


def affects(component, paths):
    """Include unclassified paths in both releases to avoid missing shared changes."""
    for path in paths:
        if path.startswith(("apps/web/", "packages/ui-kit/")):
            if component == "web":
                return True
        elif path.startswith("apps/api/"):
            if component == "api":
                return True
        else:
            return True
    return False


def notes(tag):
    component, _ = common.parse_tag(tag)
    previous = common.previous_tag(tag)
    revision = f"{previous}..{tag}" if previous else tag
    commits = common.run("git", "rev-list", "--reverse", revision).splitlines()
    lines = [f"## {tag}", "", "### Изменения", ""]
    count = 0
    for commit in commits:
        # Treat renames as deletion plus addition so both components are included.
        paths = common.run("git", "diff-tree", "--root", "--no-commit-id", "--name-only",
                           "--no-renames", "-r", commit).splitlines()
        if affects(component, paths):
            subject = common.run("git", "show", "-s", "--format=%s", commit)
            lines.append(f"- {subject} ([{commit[:7]}](https://github.com/{common.REPOSITORY}/commit/{commit}))")
            count += 1
    if not count:
        lines.append("- Нет изменений файлов компонента в этом диапазоне.")
    if previous:
        lines.extend(["", f"[Полное сравнение](https://github.com/{common.REPOSITORY}/compare/{previous}...{tag})"])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    args = parser.parse_args()
    print(notes(args.tag))


if __name__ == "__main__":
    main()
