#!/usr/bin/env python3
"""Build the Spigot adapter against a user-provided Spigot 26.4 bundler jar."""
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
    with zipfile.ZipFile(upstream) as z:
        for info in z.infolist():
            name = info.filename
            if info.is_dir() or name in ("plugin.yml", "META-INF/MANIFEST.MF", "META-INF/tgbridge-paper.kotlin_module") or name.startswith("dev/vanutp/tgbridge/paper/"):
                continue
            add(name, z.read(info))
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
        assert z.testzip() is None
        assert not any(n.startswith("dev/vanutp/tgbridge/paper/") for n in z.namelist())
        with zipfile.ZipFile(upstream) as original:
            for name in original.namelist():
                if name.startswith("dev/vanutp/tgbridge/common/") and name.endswith(".class"):
                    if z.read(name) != original.read(name):
                        raise ValueError(f"Core was modified: {name}")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--spigot", type=Path, required=True, help="Your own Spigot 26.4 bundler jar; never published")
    p.add_argument("--jdk", type=Path, required=True, help="Java 25 JDK root")
    p.add_argument("--cache", type=Path, required=True, help="Verified dependency download directory")
    p.add_argument("--output", type=Path, required=True, help="New/existing output folder")
    args = p.parse_args()
    cache = args.cache.resolve(); cache.mkdir(parents=True, exist_ok=True)
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=True)
    javac = args.jdk.resolve() / "bin" / ("javac.exe" if os.name == "nt" else "javac")
    rows = json.loads((ROOT / "dependencies.json").read_text())
    deps = {row["name"]: dependency(row, cache) for row in rows}
    with tempfile.TemporaryDirectory(prefix="tgbridge-build-") as temp:
        work = Path(temp); classes = work / "classes"; classes.mkdir()
        cp = os.pathsep.join(map(str, [*deps.values(), *spigot_classpath(args.spigot.resolve(), work)]))
        subprocess.run([str(javac), "--release", "25", "-proc:none", "-encoding", "UTF-8",
                        "-classpath", cp, "-d", str(classes),
                        *map(str, sorted((ROOT / "src").rglob("*.java")))], check=True)
        artifact = output / f"tgbridge-{VERSION}.jar"
        assemble(artifact, deps[UPSTREAM], rows, deps, classes)
        shutil.copyfile(deps[KOTLIN], output / KOTLIN)
        for path in (artifact, output / KOTLIN):
            print(f"{sha(path.read_bytes())}  {path}")
if __name__ == "__main__":
    main()
