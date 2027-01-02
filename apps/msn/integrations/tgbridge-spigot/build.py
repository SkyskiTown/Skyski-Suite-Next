#!/usr/bin/env python3
"""Reproduce the original Paper release and the additive Spigot 26.4 adapter."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
VERSION = "0.9.14-skyski-spigot.1"
UPSTREAM = "tgbridge-0.9.14-paper.jar"
KOTLIN = "KotlinMC-2.2.20.jar"
PAPER_PREFIX = "dev/vanutp/tgbridge/paper/"
PAPER_MODULE = "META-INF/tgbridge-paper.kotlin_module"
REPLACED = {"plugin.yml", "META-INF/MANIFEST.MF"}

def paper_only(name):
    return name == PAPER_MODULE or name.startswith(PAPER_PREFIX)

def upstream_entries(path):
    """Retain unique file payloads; identical upstream duplicate entries are harmless."""
    entries = {}
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            data = z.read(info)
            if info.filename in entries and entries[info.filename] != data:
                raise ValueError(f"Conflicting upstream jar entry: {info.filename}")
            entries[info.filename] = data
    return entries

def verify_spigot_preservation(upstream, artifact):
    """Compare every original non-Paper file, not just the common classes."""
    original = upstream_entries(upstream)
    preserved = {n: data for n, data in original.items()
                 if not paper_only(n) and n not in REPLACED}
    actual = upstream_entries(artifact)
    for name, data in preserved.items():
        if actual.get(name) != data:
            raise ValueError(f"Upstream non-platform entry changed or missing: {name}")
    if any(paper_only(n) for n in actual):
        raise ValueError("Paper platform entries remain in the Spigot artifact")
    return {
        "unchanged_upstream_entries": len(preserved),
        "unchanged_common_classes": sum(n.startswith("dev/vanutp/tgbridge/common/")
                                        and n.endswith(".class") for n in preserved),
        "removed_paper_entries": sorted(n for n in original if paper_only(n)),
        "replaced_packaging_entries": sorted(n for n in original if n in REPLACED),
        "added_entries": len(actual.keys() - original.keys()),
    }

def copy_original(source, destination, expected_sha):
    """Keep the official Paper distribution byte-for-byte; no repackaging."""
    verify(source.read_bytes(), expected_sha, source.name)
    shutil.copyfile(source, destination)
    verify(destination.read_bytes(), expected_sha, destination.name)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify(data, expected, name):
    if sha(data) != expected:
        raise ValueError(f"SHA-256 mismatch: {name}")

def dependency(row, cache):
    path = cache / row["name"]
    if not path.exists():
        request = urllib.request.Request(row["url"], headers={"User-Agent": "Skyski-Suite-Next-build/1.0"})
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read(64 * 1024 * 1024 + 1)
        if len(data) > 64 * 1024 * 1024:
            raise ValueError(f"Dependency too large: {path.name}")
        verify(data, row["sha256"], path.name)
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as t:
            t.write(data)
        os.replace(t.name, path)
    verify(path.read_bytes(), row["sha256"], path.name)
    return path

def spigot_classpath(server, target):
    paths = []
    with zipfile.ZipFile(server) as z:
        for section in ("versions", "libraries"):
            lines = z.read(f"META-INF/{section}.list").decode().splitlines()
            for line in lines:
                digest, file = line.split(" *", 1)
                name = PurePosixPath(file)
                if name.name != file or not file.endswith(".jar") or len(digest) != 64:
                    raise ValueError(f"Unexpected Spigot bundler entry: {file}")
                entry = f"META-INF/{section}/{file}"
                # Spigot lists the unpatched vanilla server even when it is
                # not distributed inside the bundler. The patched version
                # in META-INF/versions is required and verified separately.
                if entry not in z.namelist() and section == "libraries" and file == "minecraft-server-26.4-R0.1-SNAPSHOT.jar":
                    continue
                data = z.read(entry)
                verify(data, digest, file)
                out = target / file
                out.write_bytes(data)
                paths.append(out)
    if not any(p.name.startswith("spigot-26.4-R0.1-") for p in paths) or not any(
            p.name.startswith("spigot-api-26.4-R0.1-") for p in paths):
        raise ValueError("Expected the Spigot 26.4 server and API jars")
    return paths

def assemble(dest, upstream, rows, deps, classes):
    entries = {}
    def add(name, data):
        if name in entries and entries[name] != data:
            raise ValueError(f"Conflicting jar entry: {name}")
        entries[name] = data
    for name, data in upstream_entries(upstream).items():
        if not paper_only(name) and name not in REPLACED:
            add(name, data)
    for row in rows:
        if not row["bundle"]:
            continue
        with zipfile.ZipFile(deps[row["name"]]) as z:
            for info in z.infolist():
                name = info.filename
                if not info.is_dir() and (name.startswith("net/kyori/") or name.startswith("META-INF/services/")):
                    add(name, z.read(info))
    for path in classes.rglob("*.class"):
        add(path.relative_to(classes).as_posix(), path.read_bytes())
    for path in ROOT.glob("LICENSE-*"):
        add("META-INF/licenses/" + path.name, path.read_bytes())
    add("plugin.yml", (ROOT / "plugin.yml").read_bytes())
    add("META-INF/MANIFEST.MF", b"Manifest-Version: 1.0\r\nImplementation-Title: TGBridge Spigot port\r\n\r\n")
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
    with zipfile.ZipFile(dest) as z:
        if z.testzip() is not None:
            raise ValueError("Spigot artifact failed ZIP integrity check")
    return verify_spigot_preservation(upstream, dest)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--platform", choices=("both", "paper", "spigot"), default="both",
                   help="Output separate platform packages (default: both)")
    p.add_argument("--spigot", type=Path, help="Your own Spigot 26.4 bundler jar; never published")
    p.add_argument("--jdk", type=Path, help="Java 25 JDK root; required for the Spigot build")
    p.add_argument("--cache", type=Path, required=True, help="Verified dependency download directory")
    p.add_argument("--output", type=Path, required=True, help="New/existing output folder")
    args = p.parse_args()
    build_spigot = args.platform in ("both", "spigot")
    build_paper = args.platform in ("both", "paper")
    if build_spigot and (args.spigot is None or args.jdk is None):
        p.error("--spigot and --jdk are required when building the Spigot package")
    cache = args.cache.resolve(); cache.mkdir(parents=True, exist_ok=True)
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=True)
    rows = json.loads((ROOT / "dependencies.json").read_text())
    expected = {row["name"]: row["sha256"] for row in rows}
    deps = {row["name"]: dependency(row, cache) for row in rows
            if build_spigot or row["name"] in (UPSTREAM, KOTLIN)}
    report = {"upstream_paper_sha256": expected[UPSTREAM], "platforms": {}}

    def record(platform, artifact, details):
        kotlin_jar = artifact.parent / KOTLIN
        copy_original(deps[KOTLIN], kotlin_jar, expected[KOTLIN])
        report["platforms"][platform] = {
            "jar": artifact.relative_to(output).as_posix(),
            "sha256": sha(artifact.read_bytes()),
            "kotlin_sha256": sha(kotlin_jar.read_bytes()),
            **details,
        }
        for path in (artifact, kotlin_jar):
            print(f"{sha(path.read_bytes())}  {path}")

    # Different directories prevent accidentally copying both tgbridge entrypoints
    # into one server. Paper is always the original upstream artifact.
    if build_paper:
        paper_dir = output / "paper"; paper_dir.mkdir(exist_ok=True)
        artifact = paper_dir / UPSTREAM
        copy_original(deps[UPSTREAM], artifact, expected[UPSTREAM])
        record("paper", artifact, {"original_jar_byte_identical": True})
    if build_spigot:
        spigot_dir = output / "spigot"; spigot_dir.mkdir(exist_ok=True)
        javac = args.jdk.resolve() / "bin" / ("javac.exe" if os.name == "nt" else "javac")
        with tempfile.TemporaryDirectory(prefix="tgbridge-build-") as temp:
            work = Path(temp); classes = work / "classes"; classes.mkdir()
            cp = os.pathsep.join(map(str, [*deps.values(), *spigot_classpath(args.spigot.resolve(), work)]))
            subprocess.run([str(javac), "--release", "25", "-proc:none", "-encoding", "UTF-8",
                            "-classpath", cp, "-d", str(classes),
                            *map(str, sorted((ROOT / "src").rglob("*.java")))], check=True)
            artifact = spigot_dir / f"tgbridge-{VERSION}.jar"
            details = assemble(artifact, deps[UPSTREAM], rows, deps, classes)
            record("spigot", artifact, details)
    (output / "preservation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
if __name__ == "__main__":
    main()
