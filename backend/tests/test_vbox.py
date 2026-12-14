from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.vbox import HostInfo, VBoxClient, VBoxError, _host_supports_3d_configuration, _version_supports_arm_3d, normalize_architecture, validate_vm_config


class ArchitectureTests(unittest.TestCase):
    def test_normalize_supported_host_names(self) -> None:
        self.assertEqual(normalize_architecture("AMD64"), "x86_64")
        self.assertEqual(normalize_architecture("aarch64"), "arm64")
        self.assertEqual(normalize_architecture("riscv64"), "unknown")

    def test_offers_native_choice_and_explains_incompatible_options(self) -> None:
        host = HostInfo("x86_64", 8, 16384, True, "7.2.0", True, None)
        options = {item["id"]: item for item in host.to_dict()["architectures"]}
        self.assertTrue(options["x86_64"]["supported"])
        self.assertFalse(options["arm64"]["supported"])
        self.assertFalse(options["x64_arm64"]["supported"])
        self.assertIn("لا يشغّل", options["arm64"]["reason"])

    def test_arm_3d_support_uses_platform_version_floor(self) -> None:
        self.assertFalse(_version_supports_arm_3d("7.1.2", "Darwin"))
        self.assertTrue(_version_supports_arm_3d("7.2.0", "Darwin"))
        self.assertTrue(_version_supports_arm_3d("7.1.2", "Windows"))

    def test_3d_configuration_respects_intel_macos_removal(self) -> None:
        self.assertTrue(_host_supports_3d_configuration("7.1.8", "Darwin", "x86_64"))
        self.assertFalse(_host_supports_3d_configuration("7.2.0", "Darwin", "x86_64"))
        self.assertFalse(_host_supports_3d_configuration(None, "Linux", "x86_64"))


class VBoxTypeTests(unittest.TestCase):
    def test_arm_host_uses_arm64_guest_os_type(self) -> None:
        client = VBoxClient(executable="VBoxManage")
        output = "ID: Other_64\nDescription: Other/Unknown (64-bit)\n\nID: Other_arm64\nDescription: Other/Unknown (ARM 64-bit)\n"
        with patch.object(client, "_run", return_value=output):
            self.assertEqual(client._select_ostype("arm64"), "Other_arm64")

    def test_x86_host_uses_x86_64_guest_os_type(self) -> None:
        client = VBoxClient(executable="VBoxManage")
        output = "ID: Other_64\nDescription: Other/Unknown (64-bit)\n\nID: Other_arm64\nDescription: Other/Unknown (ARM 64-bit)\n"
        with patch.object(client, "_run", return_value=output):
            self.assertEqual(client._select_ostype("x86_64"), "Other_64")

    def test_arm_vm_creation_uses_native_ostype_and_virtio_scsi(self) -> None:
        client = VBoxClient(executable="VBoxManage")
        host = HostInfo("arm64", 8, 16384, True, "7.2.0", True, "/tmp/vbox-vms", (), True)
        payload = {
            "name": "Build-VM", "architecture": "arm64", "memoryMb": 4096,
            "vcpuCount": 4, "cpuExecutionCap": 85, "diskSizeGb": 48,
            "vramMb": 128, "accelerate3d": True, "isoPath": "",
        }
        with patch.object(client, "host_info", return_value=host), patch.object(client, "list_vms", return_value=[]), patch.object(client, "_select_ostype", return_value="Other_arm64"), patch.object(client, "_run") as run:
            client.create_vm(payload)

        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn(["createvm", "--name", "Build-VM", "--ostype", "Other_arm64", "--register", "--basefolder", "/tmp/vbox-vms"], commands)
        modify = next(command for command in commands if command[0] == "modifyvm")
        self.assertIn("--accelerate-3d", modify)
        self.assertNotIn("--hwvirtex", modify)
        self.assertNotIn("--nested-paging", modify)
        self.assertEqual(modify[modify.index("--nic-type1") + 1], "82540EM")
        self.assertIn(["storagectl", "Build-VM", "--name", "SCSI", "--add", "scsi", "--controller", "VirtioSCSI", "--portcount", "2"], commands)
        self.assertTrue(any(command[:3] == ["storageattach", "Build-VM", "--storagectl"] and "SCSI" in command for command in commands))


class VmConfigTests(unittest.TestCase):
    def setUp(self) -> None:
        self.host = HostInfo("x86_64", 8, 16384, True, "7.2.0", True, None, (), True)
        self.payload = {
            "name": "Build-VM",
            "architecture": "x86_64",
            "memoryMb": 4096,
            "vcpuCount": 4,
            "cpuExecutionCap": 85,
            "diskSizeGb": 48,
            "vramMb": 128,
            "accelerate3d": True,
            "isoPath": "",
        }

    def test_valid_native_configuration(self) -> None:
        config = validate_vm_config(self.payload, self.host)
        self.assertEqual(config["vcpuCount"], 4)
        self.assertEqual(config["cpuExecutionCap"], 85)
        self.assertTrue(config["accelerate3d"])

    def test_cross_architecture_guest_is_rejected(self) -> None:
        payload = {**self.payload, "architecture": "arm64"}
        with self.assertRaisesRegex(VBoxError, "يجب أن تطابق"):
            validate_vm_config(payload, self.host)

    def test_hybrid_architecture_is_rejected(self) -> None:
        payload = {**self.payload, "architecture": "x64_arm64"}
        with self.assertRaisesRegex(VBoxError, "ليس معمارية"):
            validate_vm_config(payload, self.host)

    def test_cpu_allocation_leaves_one_logical_thread_for_host(self) -> None:
        payload = {**self.payload, "vcpuCount": 8}
        with self.assertRaisesRegex(VBoxError, "بين 1 و7"):
            validate_vm_config(payload, self.host)

    def test_memory_guard_preserves_host_reserve(self) -> None:
        payload = {**self.payload, "memoryMb": 15000}
        with self.assertRaisesRegex(VBoxError, "يترك مساحة"):
            validate_vm_config(payload, self.host)

    def test_name_cannot_be_used_for_command_injection(self) -> None:
        payload = {**self.payload, "name": "vm; rm -rf /"}
        with self.assertRaisesRegex(VBoxError, "اسم الآلة"):
            validate_vm_config(payload, self.host)

    def test_iso_requires_existing_absolute_iso_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "installer.iso"
            path.write_bytes(b"sample")
            payload = {**self.payload, "isoPath": str(path)}
            config = validate_vm_config(payload, self.host)
            self.assertEqual(config["isoPath"], str(path.resolve()))
        payload = {**self.payload, "isoPath": "/does/not/exist.iso"}
        with self.assertRaisesRegex(VBoxError, "ملف ISO موجود"):
            validate_vm_config(payload, self.host)

    def test_virtualization_disabled_is_rejected(self) -> None:
        host = HostInfo("x86_64", 8, 16384, True, "7.2.0", False, None)
        with self.assertRaisesRegex(VBoxError, "VT-x أو AMD-V"):
            validate_vm_config(self.payload, host)


if __name__ == "__main__":
    unittest.main()
