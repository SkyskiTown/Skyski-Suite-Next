"""One-shot archive transfer; no code from the source repositories is executed."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "legacy-index"
MANIFEST = json.loads((INDEX / "source-refs.json").read_text())
REPOS = {"Skyski-Suite", "Skyski-MSN", "Skyski-MSN-Bridge", "Skyski-Shared-Email"}
if set(MANIFEST) != REPOS or os.environ.get("GITHUB_REPOSITORY") != "SkyskiTown/Skyski-Suite-Next":
    raise RuntimeError("Unexpected migration scope")


def git(*args, cwd=ROOT, capture=False):
    return subprocess.run(["git", *args], cwd=cwd, check=True, text=True,
                          capture_output=capture, timeout=600).stdout if capture else subprocess.run(
        ["git", *args], cwd=cwd, check=True, timeout=600).returncode


def api(path):
    # All requests are to explicitly named public source repositories.
    url = "https://api.github.com/repos/SkyskiTown/" + path
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "SkyskiSuiteArchive"}
    for auth in (True, False):
        req = urllib.request.Request(url, headers=headers)
        if auth:
            req.add_header("Authorization", "Bearer " + os.environ["GH_TOKEN"])
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                data = json.load(response)
                if 'rel="next"' in response.headers.get("Link", ""):
                    raise RuntimeError("Paginated source metadata: stop rather than truncate")
                return data
        except urllib.error.HTTPError as e:
            if auth and e.code in (403, 404):
                continue
            raise
    raise RuntimeError("Source metadata unavailable")


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True)+"\n", encoding="utf-8")


def download_assets(name, releases, out):
    total = 0
    for release in releases:
        tag = release["tag_name"]
        if not re.fullmatch(r"[A-Za-z0-9._-]+", tag):
            raise RuntimeError("Unexpected release tag")
        folder = out / "releases" / tag
        folder.mkdir(parents=True, exist_ok=True)
        files = {}
        for asset in release["assets"]:
            filename = asset["name"]
            if Path(filename).name != filename or filename in ("", ".", ".."):
                raise RuntimeError("Invalid release asset filename")
            url = asset["browser_download_url"]
            if not url.startswith(f"https://github.com/SkyskiTown/{name}/releases/download/"):
                raise RuntimeError("Unexpected asset origin")
            dest = folder / filename
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "SkyskiSuiteArchive"}),
                                        timeout=90) as response, dest.open("wb") as handle:
                while True:
                    block = response.read(1024*1024)
                    if not block:
                        break
                    handle.write(block)
            if dest.stat().st_size != asset["size"]:
                raise RuntimeError("Release asset size mismatch")
            digest = hashlib.sha256(dest.read_bytes()).hexdigest()
            if asset.get("digest") and asset["digest"] != "sha256:"+digest:
                raise RuntimeError("Release asset digest mismatch")
            files[filename] = digest
            total += 1
        # Match the old release's own signed/recorded checksums when supplied.
        for filename in files:
            if filename.startswith("SHA256SUMS"):
                for line in (folder/filename).read_text().splitlines():
                    if not line.strip():
                        continue
                    checksum, original = line.split(None, 1)
                    original = original.lstrip("*")
                    if files.get(original) != checksum.lower():
                        raise RuntimeError("Original release SHA-256 checksum mismatch")
        save_json(folder/"asset-sha256.json", files)
    return total


def main():
    expected_dest = {}
    result = {}
    with tempfile.TemporaryDirectory(prefix="skyski-archive-") as temp:
        for name, expected in sorted(MANIFEST.items()):
            remote = f"https://github.com/SkyskiTown/{name}.git"
            source = Path(temp)/f"{name}.git"
            git("clone", "--mirror", remote, str(source))
            actual = dict(line.split(" ", 1) for line in git("for-each-ref",
                          "--format=%(refname) %(objectname)", "refs/heads", "refs/tags",
                          cwd=source, capture=True).splitlines())
            if actual != expected:
                raise RuntimeError(f"Source refs changed for {name}; do not delete it")
            git("fsck", "--full", "--no-reflogs", cwd=source)
            git("fetch", "--no-tags", str(source),
                f"refs/heads/*:refs/heads/archive/{name}/*",
                f"refs/tags/*:refs/tags/archive/{name}/*")
            for ref, sha in expected.items():
                parts = ref.split("/", 2)
                target = "/".join(parts[:2]+["archive", name, parts[2]])
                assert git("rev-parse", target, capture=True).strip() == sha
                expected_dest[target] = sha
            out = INDEX/"metadata"/name
            out.mkdir(parents=True, exist_ok=True)
            info = api(name)
            if info.get("private"):
                raise RuntimeError("Refusing to archive private source")
            releases = api(name+"/releases?per_page=100")
            issues = api(name+"/issues?state=all&per_page=100")
            pulls = api(name+"/pulls?state=all&per_page=100")
            # Current user-owned repositories have no issues/PRs; fail rather
            # than implying comments and reviews were migrated if that changes.
            if issues or pulls:
                raise RuntimeError(f"New issues or pull requests found in {name}; review before deletion")
            for file, data in (("repository.json",info),("releases.json",releases),
                               ("issues.json",issues),("pulls.json",pulls)):
                save_json(out/file,data)
            for release in releases:
                if release["tag_name"] not in {r.removeprefix("refs/tags/") for r in expected if r.startswith("refs/tags/")}:
                    raise RuntimeError("Release tag missing from Git archive")
            assets = download_assets(name,releases,out)
            result[name] = {"branches": sum(r.startswith("refs/heads/") for r in actual),
                          "tags": sum(r.startswith("refs/tags/") for r in actual),
                          "commits": int(git("rev-list","--all","--count",cwd=source,capture=True)),
                          "releases": len(releases), "assets": assets}
            print("Verified source",name,result[name],flush=True)

        # Copy exact refs, never force or overwrite. Token is only the checkout
        # credential scoped to the destination repository.
        refs = [f"{r}:{r}" for r in sorted(expected_dest)]
        git("push", "--atomic", "origin", *refs)
        remote_refs = {}
        for line in git("ls-remote","--refs","origin","refs/heads/archive/*","refs/tags/archive/*",
                        capture=True).splitlines():
            sha,ref = line.split()
            remote_refs[ref] = sha
        for ref,sha in expected_dest.items():
            if remote_refs.get(ref) != sha:
                raise RuntimeError("Destination SHA mismatch: "+ref)
        save_json(INDEX/"verified-destination-refs.json",expected_dest)
        save_json(INDEX/"migration-result.json",result)
        git("add","legacy-index")
        git("-c","user.name=github-actions[bot]","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit","-m","Preserve historical release assets and verified exact Git refs")
        git("push","origin","HEAD:refs/heads/archive/migration-index")
        print("PASS: exact history refs and original release assets archived; old repos not yet deleted",flush=True)

if __name__ == "__main__":
    main()
