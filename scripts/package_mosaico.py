#!/usr/bin/env python3
"""Build and validate offline Iris firmware and Mosaico Ideas release archives."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "firmware/targets/esp_mosaico"
UTILS = PROJECT / "vendor/esp-mosaico-utils"
UTILS_COMMIT = "be151ae047014e79a9c7ae0092dd203844499003"
IRIS_IDF_COMMIT = "7b9cc1ac79f865983f59bb8ff3ff43eb74ff1dbe"
IDEAS_TOOLS_COMMIT = "f58f4f9e5363f908b17a8e1ea8fdf4dd77561ef1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_checkout(path: Path, commit: str) -> None:
    def git(*arguments: str) -> str:
        return subprocess.check_output(["git", "-C", str(path), *arguments], text=True).strip()

    require((path / ".git").exists() and git("rev-parse", "HEAD") == commit
            and not git("status", "--porcelain", "--ignore-submodules=none"),
            f"Expected clean checkout of {commit} at {path}")


def validate_build(build: Path, vibe_managed: bool) -> tuple[dict, dict]:
    description = json.loads((build / "project_description.json").read_text())
    name = "mosaico_usage_panel_iris" if vibe_managed else "mosaico_usage_panel"
    require(description["target"] == "esp32s31" and
            description["project_name"] == name and description["app_bin"] == f"{name}.bin" and
            Path(description["project_path"]).resolve() == PROJECT and
            Path(description["build_dir"]).resolve() == build,
            "Build does not belong to the ESP-Mosaico application")
    sys.path.insert(0, str(ROOT / "bridge/src"))
    from quotaframe_bridge.targets import TARGETS_BY_ID
    from quotaframe_bridge.versioning import SemVer

    target = TARGETS_BY_ID["esp_mosaico"]
    SemVer.parse(description["project_version"])
    config = json.loads((build / "config/sdkconfig.json").read_text())
    if vibe_managed:
        sdk = Path(description["idf_path"])
        check_checkout(sdk, IRIS_IDF_COMMIT)
        modules = subprocess.check_output(["git", "-C", str(sdk), "submodule", "status"], text=True)
        require(modules and all(line.startswith(" ") for line in modules.splitlines()),
                "Initialize the pinned Iris SDK submodules before building")
    for key, expected in {
        "PARTITION_TABLE_CUSTOM_FILENAME": "partitions.iris.csv" if vibe_managed else "partitions.csv",
        "BOOTLOADER_APP_ROLLBACK_ENABLE": True,
        "BT_NIMBLE_ENABLED": True,
        "MOSAICO_VIBE_MANAGED": vibe_managed,
        "USB_HS_CONSOLE_USB_CDC_AUTO_INIT": not vibe_managed,
        "ESP_IRIS_ENABLE": vibe_managed,
        "ESP_IRIS_TRANSPORT_USB": vibe_managed,
        "ESP_IRIS_OTA": False,
        "ESP_IRIS_SYSTEM_UPDATE": False,
        "ESP_MOSAICO_APP_AUTO_ACCEPT": False,
        "ESP_DESKTOP_BUDDY_FOLDER_PUSH_MAX_TRANSFER_BYTES": (
            7275008 if vibe_managed else target.ota_transfer_bytes),
    }.items():
        require(config.get(key, False) == expected, f"Unexpected effective setting: {key}")
    flash = json.loads((build / "flasher_args.json").read_text())
    files = {int(offset, 0): (build / name).resolve() for offset, name in flash["flash_files"].items()}
    if vibe_managed:
        base = UTILS / "esp-mosaico-vibe-mode/firmware/vibe-mode/prebuilt/recovery"
        reviewed = json.loads((base / "manifest.json").read_text())
        for component in ("bootloader", "recovery"):
            entry = reviewed["images"][component]
            path = base / entry["file"]
            require(path.stat().st_size == entry["size"] and sha256(path) == entry["sha256"],
                    f"Reviewed {component} image hash mismatch")
            require(files.get(int(entry["offset"], 0)) == path.resolve(),
                    f"Iris flash plan must contain the reviewed {component}")
        expected = {0x10: (0x210000, 0x6F0000, b"main_app", 0),
                    0x11: (0x900000, 0x6F0000, b"ota_1", 0)}
        metadata_offset = 0x9000
    else:
        require(files.get(0x2000) == build / "bootloader/bootloader.bin",
                "Standard firmware must use its own ESP-IDF bootloader")
        expected = {0x10: (0x10000, target.ota_partition_bytes, b"ota_0", 0),
                    0x11: (0x820000, target.ota_partition_bytes, b"ota_1", 0)}
        metadata_offset = 0x810000
    app_offset, capacity, _, _ = expected[0x10]
    offsets = {0x2000, 0x8000, metadata_offset, app_offset}
    if vibe_managed:
        offsets.add(0x20000)
    require(set(files) == offsets and files[0x8000] == build / "partition_table/partition-table.bin"
            and files[metadata_offset] == build / "ota_data_initial.bin"
            and files[app_offset] == build / description["app_bin"],
            "Unexpected Mosaico native flash plan")
    require(files[app_offset].stat().st_size <= capacity, "Application exceeds its partition")
    table = files[0x8000].read_bytes()
    slots = {}
    for offset in range(0, len(table), 32):
        magic, kind, subtype, start, size, label, flags = struct.unpack_from("<HBBII16sI", table, offset)
        if magic != 0x50AA:
            break
        if kind == 0 and 0x10 <= subtype <= 0x1F:
            require(subtype not in slots, "Duplicate OTA partition subtype")
            slots[subtype] = (start, size, label.split(b"\0", 1)[0], flags)
    require(slots == expected, f"Built partition table differs from the {name} layout")
    require((build / "ota_data_initial.bin").read_bytes() == b"\xff" * 8192,
            "Application installation requires blank otadata without a Vibe bootstrap marker")
    return description, flash


def package(build: Path, iris_build: Path, output: Path, firmware_only: bool,
            ideas_tools: Path = ROOT / "build-mosaico-ideas-utils") -> dict:
    check_checkout(UTILS, UTILS_COMMIT)
    host = ideas_tools.resolve()
    check_checkout(host, IDEAS_TOOLS_COMMIT)
    require(json.loads((host / "mosaico-tools/product_contract.json").read_text()) ==
            json.loads((UTILS / "esp-mosaico-vibe-mode/product_contract.json").read_text()),
            "Ideas tools and the application adapter disagree on the product contract")
    description, flash = validate_build(build, vibe_managed=False)
    iris_description, _ = validate_build(iris_build, vibe_managed=True)
    # Both checkouts provide esp_iris, but only the Ideas revision handles S31 warm resets.
    runtime = iris_description["build_component_info"]["esp_iris"]
    component = host / "ESP-Iris/components/esp_iris"
    require(Path(runtime["dir"]).resolve() == component and
            component / "src/esp_iris_restart_s31.c" in {Path(p).resolve() for p in runtime["sources"]},
            "Rebuild Iris with the pinned S31 restart component before packaging")
    require(iris_description["project_version"] == description["project_version"],
            "Normal and Iris builds must use the same firmware version")
    inputs = (PROJECT, ROOT / "scripts", ROOT / "docs", build, iris_build)
    require(output != ROOT and output != Path.home() and output != Path(output.anchor)
            and all(output != source and output not in source.parents for source in inputs),
            "Output must not contain source files or the input build")
    sys.path[:0] = [str(host / "mosaico-tools/tools"),
                   str(host / "ESP-Iris/components/esp_iris/tools"), str(host)]
    from iris_gateway.system_update import build_system_update_bundle
    from iris_gateway.firmware import inspect_firmware_image
    from mosaico_cli.ideas_firmware import validate_firmware
    from mosaico_cli.product_contract import validate_application_config

    validate_application_config(iris_build)

    version = description["project_version"]
    image = inspect_firmware_image((build / description["app_bin"]).read_bytes())
    require(image.chip_id == 32 and image.project_name == description["project_name"]
            and image.version == version, "Application descriptor differs from build metadata")
    require(image.elf_sha256 == sha256(build / description["app_elf"]),
            "Application and ELF are from different builds")
    iris_image = inspect_firmware_image((iris_build / iris_description["app_bin"]).read_bytes())
    require(iris_image.chip_id == 32 and iris_image.project_name == iris_description["project_name"]
            and iris_image.version == version and iris_image.sha256 != image.sha256,
            "Iris application must be a distinct, version-matched Vibe-managed build")
    require(iris_image.elf_sha256 == sha256(iris_build / iris_description["app_elf"]),
            "Iris application and ELF are from different builds")
    prefix = f"espressif-esp-mosaico-v{version}"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mosaico-package-", dir=output) as temporary:
        stage = Path(temporary)
        subprocess.run([
            sys.executable, str(host / "mosaico-tools/tools/prepare_system_update.py"),
            "--partition-csv", str(PROJECT / "partitions.iris.csv"),
            "--partition-table", str(iris_build / "partition_table/partition-table.bin"),
            "--application", str(iris_build / iris_description["app_bin"]),
            "--stage-dir", str(stage), "--release", version,
        ], check=True)
        manifest = json.loads((stage / "manifest.json").read_text())
        iris = build_system_update_bundle(stage / f"{prefix}.irisfw", manifest, stage)
        checked, members = validate_firmware(iris.read_bytes())
        require(checked["release"] == version and set(members) ==
                {"manifest.json", "partition-table.bin", "ota_0.bin"} and
                members["ota_0.bin"] == (iris_build / iris_description["app_bin"]).read_bytes() and
                members["partition-table.bin"] ==
                (iris_build / "partition_table/partition-table.bin").read_bytes().ljust(4096, b"\xff"),
                "Iris payload differs from the validated application or partition table")
        full = stage / f"{prefix}-full.bin"
        command = [sys.executable, "-m", "esptool", "--chip", "esp32s31", "merge-bin", "--output", str(full)]
        for key, value in flash["flash_settings"].items():
            command += ["--" + key.replace("_", "-"), value]
        for offset, name in sorted(flash["flash_files"].items(), key=lambda item: int(item[0], 0)):
            command += [offset, str((build / name).resolve())]
        subprocess.run(command, check=True)
        for offset, name in flash["flash_files"].items():
            data = (build / name).read_bytes()
            start = int(offset, 0)
            require(full.read_bytes()[start:start + len(data)] == data,
                    f"Full image differs from its input at {offset}")
        app = stage / f"{prefix}-ota.bin"
        shutil.copyfile(build / description["app_bin"], app)
        artifacts = [iris, full, app]
        if not firmware_only:
            from mosaico_cli.ideas_archive import package_project
            from mosaico_cli.ideas_release import validate_release

            archive = stage / f"{prefix}-community.zip"
            package_project(PROJECT, archive, bundle=iris)
            release = validate_release(archive)
            require(release.files[release.manifest["firmware"]["path"]] == iris.read_bytes(),
                    "Community archive did not preserve the verified Iris application")
            require(release.manifest["project"].get("category_id") and
                    release.manifest["project"].get("content_type", "software") == "software",
                    "Ideas upload requires a software category ID")
            artifacts.append(archive)
        sources = [ROOT / ".mosaico.json", PROJECT / "CMakeLists.txt", PROJECT / "partitions.csv", PROJECT / "partitions.iris.csv",
                   PROJECT / "sdkconfig.defaults", PROJECT / "dependencies.lock",
                   PROJECT / "dependencies.iris.lock",
                   PROJECT / "sdkconfig.iris.defaults", PROJECT / "main/Kconfig.projbuild",
                   PROJECT / "main/CMakeLists.txt", *sorted((PROJECT / "main").glob("*.cpp")),
                   *sorted((PROJECT / "main").glob("*.hpp")),
                   PROJECT / "mosaico-ideas.json", Path(__file__), ROOT / "scripts/requirements-mosaico.txt",
                   ROOT / "bridge/src/quotaframe_bridge/targets.py",
                   ROOT / "firmware/components/usage_ble/src/nimble_status.c",
                   *sorted((ROOT / "firmware/components/usage_ble").rglob("*.cpp")),
                   *sorted((ROOT / "firmware/components/usage_ble").rglob("*.hpp")),
                   *sorted((PROJECT / "community").rglob("*"))]
        sdk = Path(description["idf_path"])
        sdk_diff = subprocess.check_output(["git", "-C", str(sdk), "diff", "HEAD", "--"])
        report = {
            "project": "QuotaFrame", "version": version, "target": "esp32s31",
            "iris_tools_commit": IDEAS_TOOLS_COMMIT, "iris_runtime_commit": IDEAS_TOOLS_COMMIT,
            "adapter_commit": UTILS_COMMIT, "adapter_base_version": "0.2.1",
            "minimum_recovery_version": checked["minimum_recovery_version"],
            "iris_layout_sha256": checked["target_layout_sha256"],
            "normal_partition_table_sha256": sha256(build / "partition_table/partition-table.bin"),
            "community_archive_validated": not firmware_only,
            "applications": {
                "normal": {"ble_ota": True, "name": image.project_name, "elf_sha256": image.elf_sha256, "sha256": image.sha256},
                "iris": {"ble_ota": False, "name": iris_image.project_name, "elf_sha256": iris_image.elf_sha256, "sha256": iris_image.sha256},
            },
            "sdk": {
                "revision": description["git_revision"],
                "commit": subprocess.check_output(["git", "-C", str(sdk), "rev-parse", "HEAD"], text=True).strip(),
                "tracked_diff_sha256": hashlib.sha256(sdk_diff).hexdigest() if sdk_diff else None,
            },
            "iris_sdk": {
                "revision": iris_description["git_revision"],
                "commit": IRIS_IDF_COMMIT,
            },
            "validation": ("official firmware validation passed" if firmware_only else
                           "official Iris and Ideas validators passed"),
            "hardware_verified": False,
            "limitations": [
                "Device installation, BLE OTA and Vibe Mode re-entry have not been verified",
                "Community server upload acceptance has not been verified",
            ],
            "artifacts": {path.name: {"size": path.stat().st_size, "sha256": sha256(path)} for path in artifacts},
            "source_sha256": {path.relative_to(ROOT).as_posix(): sha256(path) for path in sources if path.is_file()},
        }
        report_path = stage / f"{prefix}-validation.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        artifacts.append(report_path)
        checksums = stage / f"{prefix}-SHA256SUMS.txt"
        checksums.write_text("".join(f"{sha256(path)}  {path.name}\n" for path in sorted(artifacts)))
        for path in [*artifacts, checksums]:
            shutil.copyfile(path, output / path.name)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, default=PROJECT / "build")
    parser.add_argument("--iris-build-dir", type=Path, default=PROJECT / "build-iris-pinned")
    parser.add_argument("--ideas-tools", type=Path, default=ROOT / "build-mosaico-ideas-utils",
                        help="Pinned ESP-Iris runtime and Ideas tools checkout")
    parser.add_argument("--output", type=Path, default=ROOT / "release/mosaico")
    parser.add_argument("--firmware-only", action="store_true", help="Skip the community ZIP and display resources")
    args = parser.parse_args()
    try:
        report = package(args.build_dir.resolve(), args.iris_build_dir.resolve(), args.output.resolve(),
                         args.firmware_only, args.ideas_tools.resolve())
    except (ValueError, OSError, RuntimeError, KeyError, struct.error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Packaging failed: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
