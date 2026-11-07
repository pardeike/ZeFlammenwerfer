#!/usr/bin/env python3
"""Package the public baseline and preserve installed legacy files in place."""

import contextlib
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = "ZeFlammenwerfer"
METADATA = {"About/About.xml", "About/Manifest.xml", "LoadFolders.xml"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tree(root):
    require(not root.is_symlink(), f"Refusing symlinked payload: {root}")
    result = {}
    for path in root.rglob("*"):
        require(not path.is_symlink(), f"Refusing symlink in payload: {path}")
        if path.is_file() and path.name != ".DS_Store" and not path.name.startswith("._"):
            result[path.relative_to(root).as_posix()] = path.read_bytes()
    return result


def frozen_files():
    record = json.loads((ROOT / "scripts/frozen-payload.json").read_text())
    actual = {
        folder + "/" + name: data
        for folder in record["roots"]
        for name, data in tree(ROOT / folder).items()
    }
    actual.update({name: (ROOT / name).read_bytes() for name in record["sharedFiles"]})
    expected = record["files"] | {
        name: digest for name, digest in record.get("optionalFiles", {}).items()
        if (ROOT / name).is_file()
    }
    require(set(actual) == set(expected), "Frozen payload has missing or additional files")
    for name, data in actual.items():
        require(hashlib.sha256(data).hexdigest() == expected[name], f"Frozen file changed: {name}")
    return actual


def legacy_baseline():
    # Local historical debug files stay frozen, but do not enter public ZIPs.
    return {name: data for name, data in frozen_files().items()
            if not name.lower().endswith((".pdb", ".mdb"))}


def package():
    frozen = legacy_baseline()
    payload = dict(frozen)
    current = tree(ROOT / "1.7")
    dlls = {name for name in current if name.endswith(".dll")}
    require(dlls == {"Assemblies/ZeFlammenwerfer.dll", "Assemblies/CrossPromotion.dll"},
            "Build 1.7 first; only ZeFlammenwerfer.dll and CrossPromotion.dll may ship")
    payload.update({"1.7/" + name: data for name, data in current.items()
                    if not name.endswith((".pdb", ".mdb", ".deps.json"))})
    for folder in ["About"]:
        payload.update({folder + "/" + name: data for name, data in tree(ROOT / folder).items()})
    for name in ["LICENSE", "README.md", "LoadFolders.xml"]:
        payload[name] = (ROOT / name).read_bytes()
    version = ET.parse(ROOT / "Directory.Build.props").findtext(".//ModVersion")
    require(ET.fromstring(payload["About/About.xml"]).findtext("modVersion") ==
            ET.fromstring(payload["About/Manifest.xml"]).findtext("version") == version,
            "About.xml and Manifest.xml must match Directory.Build.props")
    folders = ET.fromstring(payload["LoadFolders.xml"])
    require([n.text for n in folders.findall("v1.6/li")] == ["/", "1.6"], "1.6 load mapping changed")
    require([n.text for n in folders.findall("v1.7/li")] == ["1.7"], "1.7 must load only 1.7/")
    require(not any("BridgeTools" in Path(n).parts or Path(n).name.startswith("RimBridgeServer")
                    or Path(n).name == "0Harmony.dll" for n in payload), "Development assembly in package")
    output = ROOT / "artifacts/package" / (NAME + ".zip")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(NAME + "/" + name, data)
    with ZipFile(output) as archive:
        require(archive.testzip() is None, "ZIP integrity check failed")
        require({n.removeprefix(NAME + "/"): archive.read(n) for n in archive.namelist()} == payload,
                "ZIP differs from package payload")
    for name, data in frozen.items():
        require(payload[name] == data, f"Packaged frozen file differs: {name}")
    return payload, frozen, output


def deploy_root(value):
    mods = Path(os.path.abspath(os.path.expanduser(value)))
    require(mods.name == "Mods" and mods.is_dir(), "RIMWORLD_MOD_DIR must name an existing Mods directory")
    require(not mods.parent.name.startswith("RimWorldMac"), "Use the RimWorld 1.7 Mods directory")
    destination = mods / NAME
    require(not destination.is_symlink(), "Refusing symlinked mod destination")
    require(not destination.exists() or destination.is_dir(), "Mod destination is not a directory")
    require(not destination.resolve().is_relative_to(ROOT), "Deployment must not overwrite the checkout")
    require(not (mods / (NAME + ".zip")).is_symlink(), "Refusing symlinked ZIP destination")
    return mods, destination


def ensure_stopped():
    args = ["tasklist", "/FO", "CSV", "/NH"] if os.name == "nt" else ["ps", "-A", "-o", "pid=,comm="]
    result = subprocess.run(args, capture_output=True, text=True)
    require(result.returncode == 0, "Cannot inspect game processes; deployment refused")
    names = [r[0] for r in csv.reader(result.stdout.splitlines()) if r] if os.name == "nt" else [
        row.strip().split(None, 1)[1] for row in result.stdout.splitlines() if len(row.strip().split(None, 1)) == 2]
    require(not any(re.fullmatch(r"RimWorld(?:Win64|Linux)?(?:\.exe)?|RimWorld by Ludeon Studios",
                                Path(name).name, re.IGNORECASE) for name in names),
            "RimWorld is running; deployment refused. This command never stops the game")


def verify_installed(destination, frozen):
    if not destination.exists():
        return {}
    installed = tree(destination)
    for name in frozen:
        require(name in installed, f"Installed legacy payload is incomplete: {name}. No files changed")
    return installed


def preserved_files(destination):
    return {
        name: (hashlib.sha256(data).hexdigest(), (destination / name).stat().st_ino,
               (destination / name).stat().st_mtime_ns)
        for name, data in tree(destination).items()
        if not name.startswith("1.7/") and name not in METADATA
    }


@contextlib.contextmanager
def deployment_lock(mods):
    key = hashlib.sha256((str(mods.resolve()) + "|" + NAME).encode()).hexdigest()
    with (Path(tempfile.gettempdir()) / ("rimworld-deploy-" + key + ".lock")).open("a+b") as handle:
        if os.name == "nt":
            import msvcrt
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def check_deploy(value):
    mods, destination = deploy_root(value)
    ensure_stopped()
    verify_installed(destination, legacy_baseline())


def deploy(value, bridge=True):
    mods, destination = deploy_root(value)
    with deployment_lock(mods):
        ensure_stopped()
        frozen = legacy_baseline()
        verify_installed(destination, frozen)
        before = preserved_files(destination) if destination.exists() else None
        companion = ROOT / "artifacts/BridgeTools" / NAME / (NAME + ".BridgeTools.dll")
        bundle = mods.parent / "BridgeTools" / NAME
        if bridge:
            require(companion.is_file(), "Build the companion before installing the pair")
            tree(bundle)
        payload, frozen, archive = package()
        ensure_stopped()
        if not destination.exists():
            with tempfile.TemporaryDirectory(prefix=".ZeFlammenwerfer-", dir=mods) as temporary:
                staged = Path(temporary) / NAME
                for name, data in payload.items():
                    target = staged / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                staged.rename(destination)
        else:
            # Preserve the complete local legacy payload, including differing
            # binaries, extra files, and their inode/mtime. The ZIP uses baseline bytes.
            if (destination / "1.7").exists():
                shutil.rmtree(destination / "1.7")
            for name, data in payload.items():
                if not name.startswith("1.7/") and name not in METADATA:
                    continue
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists() or target.read_bytes() != data:
                    target.write_bytes(data)
        if bridge:
            bundle.mkdir(parents=True, exist_ok=True)
            shutil.copy2(companion, bundle / companion.name)
            require((bundle / companion.name).read_bytes() == companion.read_bytes(), "Companion copy differs")
        shutil.copy2(archive, mods / archive.name)
        installed = tree(destination)
        require({n: data for n, data in installed.items() if n.startswith("1.7/")} ==
                {n: data for n, data in payload.items() if n.startswith("1.7/")},
                "Installed 1.7 payload differs from ZIP")
        require(all(installed[name] == payload[name] for name in METADATA),
                "Installed version metadata differs from ZIP")
        if before is not None:
            require(preserved_files(destination) == before,
                    "Installed legacy bytes, inode or mtime changed")
        else:
            require(installed == payload, "Fresh installation differs from ZIP")
        require((mods / archive.name).read_bytes() == archive.read_bytes(), "Installed ZIP differs")
        verify_installed(destination, frozen)
        frozen_files()


if __name__ == "__main__":
    try:
        action = sys.argv[1:]
        if action == ["verify"]:
            frozen_files()
        elif action == ["package"]:
            package()
        elif len(action) == 2 and action[0] == "check-deploy":
            check_deploy(action[1])
        elif len(action) == 3 and action[0] == "deploy":
            deploy(action[1], action[2] != "false")
        else:
            raise ValueError("Use package.py verify|package|check-deploy MODS|deploy MODS BRIDGE")
    except (OSError, ValueError) as error:
        print("error: " + str(error), file=sys.stderr)
        sys.exit(1)
