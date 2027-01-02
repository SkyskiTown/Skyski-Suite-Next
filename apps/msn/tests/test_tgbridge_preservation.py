"""Local, network-free checks for the TGBridge platform packaging boundary."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile

BUILD = Path(__file__).resolve().parents[1] / "integrations" / "tgbridge-spigot" / "build.py"
SPEC = importlib.util.spec_from_file_location("tgbridge_port_build", BUILD)
port = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(port)


class TGBridgePreservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.original = self.root / "original.jar"
        self.artifact = self.root / "adapter.jar"
        self.shared = {
            "dev/vanutp/tgbridge/common/Core.class": b"original core",
            "dev/vanutp/tgbridge/common/jvm25/Version.class": b"jdk adapter",
            "okhttp3/Client.class": b"transport",
            "assets/tgbridge/lang/zh_cn.json": b"original translation",
            "META-INF/tgbridge-common.kotlin_module": b"original metadata",
            "LICENSE_tgbridge": b"original license",
        }
        self.platform = {
            "dev/vanutp/tgbridge/paper/PaperBootstrap.class": b"upstream platform",
            "META-INF/tgbridge-paper.kotlin_module": b"upstream platform metadata",
        }
        self.metadata = {"plugin.yml": b"main: Paper", "META-INF/MANIFEST.MF": b"origin"}
        self.port_only = {"dev/skyski/tgbridge/spigot/SpigotBootstrap.class": b"new platform"}
        self.write(self.original, {**self.shared, **self.platform, **self.metadata})
        self.write(self.artifact, {**self.shared, **self.port_only, **self.metadata, "plugin.yml": b"main: Spigot"})

    @staticmethod
    def write(path, entries):
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in entries.items():
                archive.writestr(name, data)

    def test_all_non_platform_entries_are_preserved(self):
        report = port.verify_spigot_preservation(self.original, self.artifact)
        self.assertEqual(report["unchanged_upstream_entries"], len(self.shared))
        self.assertEqual(report["unchanged_common_classes"], 2)
        self.assertEqual(report["removed_paper_entries"], sorted(self.platform))
        self.assertEqual(report["replaced_packaging_entries"], sorted(self.metadata))
        self.assertEqual(report["added_entries"], 1)

    def test_modified_transport_or_resource_is_rejected(self):
        for name in ("okhttp3/Client.class", "assets/tgbridge/lang/zh_cn.json", "LICENSE_tgbridge"):
            with self.subTest(name=name):
                self.write(self.artifact, {**self.shared, **self.port_only, name: b"changed"})
                with self.assertRaisesRegex(ValueError, "changed or missing"):
                    port.verify_spigot_preservation(self.original, self.artifact)

    def test_missing_metadata_is_rejected(self):
        entries = {**self.shared, **self.port_only}
        del entries["META-INF/tgbridge-common.kotlin_module"]
        self.write(self.artifact, entries)
        with self.assertRaisesRegex(ValueError, "changed or missing"):
            port.verify_spigot_preservation(self.original, self.artifact)

    def test_paper_code_in_spigot_package_is_rejected(self):
        self.write(self.artifact, {**self.shared, **self.port_only, **self.platform})
        with self.assertRaisesRegex(ValueError, "Paper platform entries remain"):
            port.verify_spigot_preservation(self.original, self.artifact)

    def test_identical_duplicate_allowed_but_conflicting_duplicate_rejected(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.original, "a") as archive:
                archive.writestr("LICENSE_tgbridge", self.shared["LICENSE_tgbridge"])
            self.assertEqual(port.upstream_entries(self.original)["LICENSE_tgbridge"], self.shared["LICENSE_tgbridge"])
            with zipfile.ZipFile(self.original, "a") as archive:
                archive.writestr("LICENSE_tgbridge", b"tampered")
        with self.assertRaisesRegex(ValueError, "Conflicting upstream jar entry"):
            port.upstream_entries(self.original)

    def test_paper_release_copied_exactly_and_hash_checked(self):
        expected = port.sha(self.original.read_bytes())
        paper = self.root / "paper.jar"
        port.copy_original(self.original, paper, expected)
        self.assertEqual(self.original.read_bytes(), paper.read_bytes())
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            port.copy_original(self.original, paper, "0" * 64)
        self.assertEqual(port.sha(paper.read_bytes()), expected)
