#!/usr/bin/python3 -I
"""Root-owned deployment entrypoint. Reads only {api, web} tags from stdin."""

import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import Request, urlopen

REPOSITORY = "evdmatvey/md-share"
IMAGE = "ghcr.io/evdmatvey/md-share-api"
BASE = Path("/srv/md-share")
CONFIG = Path("/etc/md-share")
SITE = "https://md.evdmatvey.ru"
TAG = re.compile(r"^(api|web)/v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
SAFE_ENV = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root"}


def selection(value):
    if not isinstance(value, dict) or set(value) != {"api", "web"}:
        raise ValueError("Expected exactly the api and web fields")
    if not value["api"] and not value["web"]:
        raise ValueError("Select at least one component")
    for component, tag in value.items():
        if not isinstance(tag, str) or (tag and (not TAG.fullmatch(tag) or not tag.startswith(component + "/"))):
            raise ValueError("Invalid component tag")
    return value


def request(url, limit=1024 * 1024, timeout=20):
    with urlopen(Request(url, headers={"User-Agent": "md-share-deploy", "Cache-Control": "no-cache"}), timeout=timeout) as response:
        if not response.url.startswith("https://"):
            raise ValueError("HTTPS required")
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("Download exceeds size limit")
        return data


def get_release(tag):
    info = json.loads(request(f"https://api.github.com/repos/{REPOSITORY}/releases/tags/{quote(tag, safe='')}"))
    if info.get("draft") or info.get("prerelease") or info.get("tag_name") != tag:
        raise ValueError("Release is not ready")
    # Construct fixed GitHub URLs instead of trusting arbitrary manifest URLs.
    prefix = f"https://github.com/{REPOSITORY}/releases/download/{quote(tag, safe='')}/"
    names = {asset["name"] for asset in info["assets"]}
    if "release.json" not in names:
        raise ValueError("Missing release manifest")
    manifest = json.loads(request(prefix + "release.json"))
    component = tag.split("/")[0]
    if manifest.get("tag") != tag or manifest.get("component") != component:
        raise ValueError("Release manifest does not match request")
    if not re.fullmatch(r"[0-9a-f]{40}", manifest.get("commit", "")):
        raise ValueError("Invalid commit")
    if component == "api":
        if not re.fullmatch(re.escape(IMAGE) + r"@sha256:[0-9a-f]{64}", manifest.get("image", "")):
            raise ValueError("Image must be a digest from the md-share API repository")
        return manifest, None
    archive = "mdshare-web-" + tag.split("/")[1] + ".tar.gz"
    if manifest.get("archive") != archive or archive not in names:
        raise ValueError("Invalid or missing web archive")
    if not re.fullmatch(r"[0-9a-f]{64}", manifest.get("sha256", "")):
        raise ValueError("Invalid checksum")
    data = request(prefix + archive, limit=256 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != manifest["sha256"]:
        raise ValueError("Web archive checksum mismatch")
    return manifest, data


def extract_web(archive, target):
    """Never extract links, devices, absolute/traversal paths or tar permissions."""
    total = 0
    seen = set()
    with tarfile.open(archive, "r:gz") as source:
        for member in source:
            path = PurePosixPath(member.name)
            if (not member.name or path.is_absolute() or ".." in path.parts
                    or "\\" in member.name or member.name in seen
                    or any(ord(char) < 32 for char in member.name)
                    or not (member.isfile() or member.isdir())):
                raise ValueError("Unsafe archive entry")
            seen.add(member.name)
            total += member.size
            if len(seen) > 20000 or total > 1024 * 1024 * 1024:
                raise ValueError("Unpacked archive exceeds limits")
            destination = target.joinpath(*path.parts)
            if member.isdir():
                destination.mkdir(parents=True, exist_ok=True, mode=0o755)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
                with source.extractfile(member) as content, destination.open("xb") as output:
                    shutil.copyfileobj(content, output)
                destination.chmod(0o644)
    if not (target / "index.html").is_file():
        raise ValueError("Archive has no index.html")


def compose(image, *args, timeout=180):
    return subprocess.run(
        ["docker", "--context", "default", "compose", "--project-directory", str(CONFIG),
         "--env-file", str(CONFIG / "production.env"), "-f", str(CONFIG / "compose.yaml"), *args],
        env={**SAFE_ENV, "API_IMAGE": image}, check=True, timeout=timeout,
        text=True, stdout=sys.stderr,
    )


def atomic_json(path, value):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w") as output:
        json.dump(value, output, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    temporary.chmod(0o600)
    temporary.replace(path)


def switch_web(target):
    temporary = BASE / "current.next"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(target)
    temporary.replace(BASE / "current")


def check_https(expected_index=None):
    for _ in range(6):
        try:
            health = json.loads(request(SITE + "/api/health", timeout=5))
            if health.get("status") != "ok":
                raise ValueError("API is not ready")
            if expected_index is not None:
                actual = request(SITE + "/?deployment=" + str(time.time_ns()), limit=16 * 1024 * 1024, timeout=5)
                if actual != expected_index:
                    raise ValueError("Public web response does not match release")
            return
        except Exception:
            time.sleep(5)
    raise RuntimeError("HTTPS readiness checks failed")


def install_web(manifest, data, temporary):
    archive = temporary / "web.tar.gz"
    archive.write_bytes(data)
    unpacked = temporary / "unpacked"
    unpacked.mkdir(mode=0o755)
    extract_web(archive, unpacked)
    assets = unpacked / "assets"
    shared = [(source, source.relative_to(assets)) for source in assets.rglob("*") if source.is_file()]
    # Workbox's hashed runtime is emitted at the build root, outside /assets.
    shared.extend((source, Path(source.name)) for source in unpacked.glob("workbox-*.js"))
    for source, relative in shared:
        destination = BASE / "assets" / relative
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
        if destination.exists():
            if destination.read_bytes() != source.read_bytes():
                raise ValueError("Asset name collision; refusing to overwrite old client assets")
        else:
            # Atomic installation: an old client must never see a partial asset.
            staging = destination.with_name(destination.name + ".next")
            shutil.copyfile(source, staging)
            staging.chmod(0o644)
            staging.replace(destination)
    destination = BASE / "releases" / manifest["tag"].replace("/", "-")
    marker = destination / ".release-sha256"
    if destination.exists():
        if not marker.is_file() or marker.read_text() != manifest["sha256"]:
            raise ValueError("Release directory already exists with different contents")
    else:
        (unpacked / ".release-sha256").write_text(manifest["sha256"])
        unpacked.rename(destination)
    return destination


def deploy(selected):
    state_path = BASE / "state.json"
    previous = json.loads(state_path.read_text()) if state_path.exists() else {}
    if not previous and not (selected["api"] and selected["web"]):
        raise ValueError("The first deployment requires both API and web")
    manifests = {}
    archives = {}
    # Artifact failures must leave the running release untouched.
    for component, tag in selected.items():
        if tag:
            manifests[component], archives[component] = get_release(tag)
    current = dict(previous)
    previous_web = (BASE / "current").readlink() if (BASE / "current").is_symlink() else None
    old_image = previous.get("api_image")
    image = manifests["api"]["image"] if "api" in manifests else old_image
    if not image:
        raise ValueError("No API image selected or installed")
    api_changed = False
    web_changed = False
    try:
        with tempfile.TemporaryDirectory(prefix="prepare-", dir=BASE / "releases") as folder:
            web_target = install_web(manifests["web"], archives["web"], Path(folder)) if "web" in manifests else None
            if "api" in manifests:
                compose(image, "pull", "api", "migrate")
                compose(image, "up", "-d", "--wait", "--wait-timeout", "120", "postgres")
                compose(image, "run", "--rm", "--no-deps", "migrate")
                api_changed = True
                compose(image, "up", "-d", "--no-deps", "--wait", "--wait-timeout", "120", "api")
                check_https()
                current.update(api=selected["api"], api_image=image, api_commit=manifests["api"]["commit"])
            if web_target:
                switch_web(web_target)
                web_changed = True
                check_https((web_target / "index.html").read_bytes())
                current.update(web=selected["web"], web_commit=manifests["web"]["commit"])
            atomic_json(state_path, current)
    except Exception:
        print("\nDeployment failed; restoring previous application versions.", file=sys.stderr, flush=True)
        if web_changed:
            if previous_web is not None:
                switch_web(previous_web)
            else:
                (BASE / "current").unlink(missing_ok=True)
        if api_changed:
            try:
                if old_image:
                    compose(old_image, "up", "-d", "--no-deps", "--wait", "--wait-timeout", "120", "api")
                    check_https()
                else:
                    compose(image, "stop", "api")
            except Exception as rollback_error:
                print(f"Automatic API recovery failed: {rollback_error}", file=sys.stderr)
        raise
    print("\n## Production deployment\n", flush=True)
    print(f"- API: `{current['api']}`\n- Image: `{current['api_image']}`\n- Web: `{current['web']}`\n- Site: {SITE}")


def main():
    if os.geteuid() != 0:
        raise PermissionError("Run through the configured sudo command")
    if len(sys.argv) != 1:
        raise ValueError("Command-line arguments are not accepted")
    os.umask(0o022)
    raw = sys.stdin.buffer.read(4097)
    if len(raw) > 4096:
        raise ValueError("Request too large")
    selected = selection(json.loads(raw))
    for path in (BASE, BASE / "releases", BASE / "assets", CONFIG,
                 CONFIG / "compose.yaml", CONFIG / "production.env"):
        if path.is_symlink() or path.stat().st_uid != 0 or path.stat().st_mode & 0o022:
            raise PermissionError(f"Must be root-owned and not group/world writable: {path}")
    with (BASE / "deploy.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deploy(selected)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"Deployment failed: {error}", file=sys.stderr)
        sys.exit(1)
