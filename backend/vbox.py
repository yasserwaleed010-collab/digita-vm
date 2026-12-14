from __future__ import annotations

import os
import platform
import json
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence


class VBoxError(RuntimeError):
    """A checked VBoxManage error suitable for returning to the local UI."""


@dataclass(frozen=True)
class HostInfo:
    host_architecture: str
    logical_cpu_count: int
    total_memory_mb: int | None
    vbox_available: bool
    vbox_version: str | None
    hardware_virtualization: bool | None
    default_machine_folder: str | None
    gpu_devices: tuple[str, ...] = ()
    three_d_acceleration_configurable: bool = False

    def to_dict(self) -> dict[str, Any]:
        architecture_choices = [
            {
                "id": "x86_64",
                "label": "x86_64 — Intel / AMD 64-bit",
                "supported": self.host_architecture == "x86_64",
                "reason": None if self.host_architecture == "x86_64" else "يتطلب مضيفًا بمعمارية x86_64؛ VirtualBox لا يحوّل تعليمات x86 إلى ARM.",
            },
            {
                "id": "arm64",
                "label": "ARM64 — AArch64",
                "supported": self.host_architecture == "arm64",
                "reason": None if self.host_architecture == "arm64" else "يتطلب مضيفًا بمعمارية ARM64؛ VirtualBox لا يشغّل ضيوف ARM على مضيف x86_64.",
            },
            {
                "id": "x64_arm64",
                "label": "x64 + ARM64 — معماريتان / هجين",
                "supported": False,
                "reason": "ليس نوع معالج افتراضيًا يدعمه VirtualBox؛ اختر ضيفًا من نفس معمارية المضيف.",
            },
        ]
        if self.host_architecture not in {"x86_64", "arm64"}:
            architecture_choices = [
                {**item, "supported": False, "reason": "تعذّر تحديد معمارية مضيف يدعمها VirtualBox لهذا الخيار."}
                for item in architecture_choices
            ]
        return {
            "hostArchitecture": self.host_architecture,
            "logicalCpuCount": self.logical_cpu_count,
            "totalMemoryMb": self.total_memory_mb,
            "vboxAvailable": self.vbox_available,
            "vboxVersion": self.vbox_version,
            "hardwareVirtualization": self.hardware_virtualization,
            "defaultMachineFolder": self.default_machine_folder,
            "gpuDevices": list(self.gpu_devices),
            "architectures": architecture_choices,
            "graphics": {
                "controller": "VMSVGA",
                "threeDAccelerationConfigurable": self.three_d_acceleration_configurable,
                "note": "هذا يهيّئ خيار 3D في VirtualBox فقط؛ تشغيله يتطلب Guest Additions وضيفًا مدعومًا وتسريعًا رسوميًا على المضيف. لا يخصص قيمة TFLOPS أو تردد GPU مستقلًا.",
            },
        }


def normalize_architecture(machine: str | None = None) -> str:
    value = (machine or platform.machine()).strip().lower()
    if value in {"x86_64", "amd64", "x64"}:
        return "x86_64"
    if value in {"aarch64", "arm64"}:
        return "arm64"
    return "unknown"


def _memory_total_mb() -> int | None:
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        try:
            match = re.search(r"^MemTotal:\s+(\d+)\s+kB", meminfo.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)
            if match:
                return max(1, int(match.group(1)) // 1024)
        except OSError:
            pass
    if hasattr(os, "sysconf"):
        try:
            pages = int(os.sysconf("SC_PHYS_PAGES"))
            page_size = int(os.sysconf("SC_PAGE_SIZE"))
            if pages > 0 and page_size > 0:
                return max(1, pages * page_size // (1024 * 1024))
        except (OSError, ValueError, TypeError):
            pass
    return None


def _detect_gpu_devices() -> tuple[str, ...]:
    """Best-effort, read-only host GPU discovery; never selects or reconfigures a GPU."""
    system = platform.system()
    try:
        if system == "Windows":
            powershell = shutil.which("powershell.exe") or shutil.which("pwsh")
            if powershell:
                result = subprocess.run(
                    [powershell, "-NoProfile", "-Command", "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name | ConvertTo-Json -Compress"],
                    capture_output=True, text=True, timeout=5, check=False,
                )
                if result.returncode == 0 and result.stdout.strip():
                    value = json.loads(result.stdout)
                    names = value if isinstance(value, list) else [value]
                    return tuple(dict.fromkeys(str(name).strip() for name in names if str(name).strip()))
        elif system == "Darwin":
            profiler = shutil.which("system_profiler")
            if profiler:
                result = subprocess.run([profiler, "-json", "SPDisplaysDataType"], capture_output=True, text=True, timeout=8, check=False)
                if result.returncode == 0:
                    data = json.loads(result.stdout)
                    displays = data.get("SPDisplaysDataType", [])
                    names = [item.get("sppci_model") or item.get("_name") for item in displays if isinstance(item, dict)]
                    return tuple(dict.fromkeys(str(name).strip() for name in names if name))
        else:
            lspci = shutil.which("lspci")
            if lspci:
                result = subprocess.run([lspci, "-mm"], capture_output=True, text=True, timeout=5, check=False)
                if result.returncode == 0:
                    names: list[str] = []
                    for line in result.stdout.splitlines():
                        if re.search(r"VGA|3D controller|Display controller", line, re.IGNORECASE):
                            parts = shlex.split(line)
                            if len(parts) >= 4:
                                names.append(" ".join(parts[2:4]))
                    if names:
                        return tuple(dict.fromkeys(names))
            names = []
            for device in sorted(Path("/sys/class/drm").glob("card[0-9]/device")):
                try:
                    vendor = (device / "vendor").read_text(encoding="ascii").strip().lower()
                    product = (device / "device").read_text(encoding="ascii").strip().lower()
                except OSError:
                    continue
                vendor_names = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel", "0x106b": "Apple"}
                names.append(f"{vendor_names.get(vendor, vendor)} GPU ({product})")
            if names:
                return tuple(dict.fromkeys(names))
            nvidia_smi = shutil.which("nvidia-smi")
            if nvidia_smi:
                result = subprocess.run([nvidia_smi, "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, timeout=5, check=False)
                if result.returncode == 0:
                    return tuple(dict.fromkeys(line.strip() for line in result.stdout.splitlines() if line.strip()))
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, TypeError, ValueError):
        return ()
    return ()


def _version_supports_arm_3d(version: str | None, host_os: str | None = None) -> bool:
    if not version:
        return False
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        return False
    minimum = (7, 2, 0) if host_os == "Darwin" else (7, 1, 2)
    return tuple(int(part) for part in match.groups()) >= minimum


def _host_supports_3d_configuration(version: str | None, host_os: str, architecture: str) -> bool:
    if not version:
        return False
    if architecture == "arm64":
        return _version_supports_arm_3d(version, host_os)
    if architecture != "x86_64":
        return False
    if host_os == "Darwin":
        match = re.match(r"(\d+)\.(\d+)\.(\d+)", version)
        if not match:
            return False
        if tuple(int(part) for part in match.groups()) >= (7, 2, 0):
            return False
    return True


def _find_vboxmanage() -> str | None:
    for candidate in ("VBoxManage", "VBoxManage.exe"):
        path = shutil.which(candidate)
        if path:
            return path
    if os.name == "nt":
        roots = [os.environ.get("ProgramFiles"), os.environ.get("ProgramW6432")]
        for root in roots:
            if root:
                path = Path(root) / "Oracle" / "VirtualBox" / "VBoxManage.exe"
                if path.is_file():
                    return str(path)
    return None


class VBoxClient:
    def __init__(self, executable: str | None = None) -> None:
        self.executable = executable or _find_vboxmanage()

    @property
    def available(self) -> bool:
        return bool(self.executable)

    def _run(self, args: Sequence[str], timeout: int = 20) -> str:
        if not self.executable:
            raise VBoxError("لم يُعثر على VBoxManage. ثبّت VirtualBox على هذا الكمبيوتر ثم أعد التشغيل.")
        try:
            result = subprocess.run(
                [self.executable, *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            raise VBoxError("انتهت مهلة انتظار VBoxManage.") from error
        except OSError as error:
            raise VBoxError(f"تعذّر تشغيل VBoxManage: {error}") from error
        output = (result.stdout or "").strip()
        if result.returncode != 0:
            detail = (result.stderr or output or f"exit code {result.returncode}").strip()
            raise VBoxError(detail[:1200])
        return output

    def host_info(self) -> HostInfo:
        version: str | None = None
        host_output = ""
        default_folder: str | None = None
        if self.available:
            try:
                version = self._run(["--version"]).splitlines()[0]
            except (VBoxError, IndexError):
                version = None
            try:
                host_output = self._run(["list", "hostinfo"])
            except VBoxError:
                host_output = ""
            try:
                system_properties = self._run(["list", "systemproperties"])
                folder_match = re.search(r"^Default machine folder:\s*(.+)$", system_properties, re.MULTILINE | re.IGNORECASE)
                if folder_match:
                    default_folder = folder_match.group(1).strip()
            except VBoxError:
                pass
        virtualization: bool | None = None
        hw_line = next((line for line in host_output.splitlines() if "virtualization" in line.lower()), "")
        if hw_line:
            lowered = hw_line.lower()
            if re.search(r"\b(vt-x|amd-v|enabled|yes)\b", lowered):
                virtualization = True
            elif re.search(r"\b(none|disabled|no|not supported)\b", lowered):
                virtualization = False
        architecture = normalize_architecture()
        three_d_configurable = self.available and _host_supports_3d_configuration(version, platform.system(), architecture)
        return HostInfo(
            host_architecture=architecture,
            logical_cpu_count=max(1, os.cpu_count() or 1),
            total_memory_mb=_memory_total_mb(),
            vbox_available=self.available,
            vbox_version=version,
            hardware_virtualization=virtualization,
            default_machine_folder=default_folder,
            gpu_devices=_detect_gpu_devices(),
            three_d_acceleration_configurable=three_d_configurable,
        )

    def list_vms(self) -> list[dict[str, Any]]:
        if not self.available:
            return []
        raw = self._run(["list", "vms"])
        machines: list[dict[str, Any]] = []
        for line in raw.splitlines():
            match = re.match(r'^"(.*)"\s+\{([^}]+)\}$', line.strip())
            if not match:
                continue
            name, uuid = match.group(1), match.group(2)
            try:
                info = self._machine_readable(name)
            except VBoxError:
                info = {}
            machines.append({
                "name": name,
                "uuid": uuid,
                "state": info.get("VMState", "unknown"),
                "osType": info.get("ostype", "Linux_64"),
                "memoryMb": _as_int(info.get("memory"), 0),
                "vcpuCount": _as_int(info.get("cpus"), 0),
                "graphicsController": info.get("graphicscontroller", "VMSVGA"),
                "accelerate3d": info.get("accelerate3d", "off").lower() == "on",
            })
        return machines

    def _machine_readable(self, name: str) -> dict[str, str]:
        output = self._run(["showvminfo", name, "--machinereadable"])
        values: dict[str, str] = {}
        for line in output.splitlines():
            if "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"')
        return values

    def _select_ostype(self, architecture: str) -> str:
        output = self._run(["list", "ostypes"])
        entries: list[tuple[str, str]] = []
        for block in re.split(r"(?=^ID:\s*)", output, flags=re.MULTILINE):
            id_match = re.search(r"^ID:\s*(\S+)", block, re.MULTILINE)
            description_match = re.search(r"^Description:\s*(.+)$", block, re.MULTILINE)
            if id_match:
                entries.append((id_match.group(1), description_match.group(1).strip() if description_match else ""))
        if architecture == "arm64":
            compatible = [(identifier, description) for identifier, description in entries if identifier.lower().endswith("arm64") or "arm 64-bit" in description.lower()]
            preferred = ["Other_arm64", "Ubuntu_arm64", "Debian_arm64", "Oracle_arm64"]
        else:
            compatible = [(identifier, description) for identifier, description in entries if identifier.lower().endswith("_64") and "arm" not in description.lower()]
            preferred = ["Other_64", "Ubuntu_64", "Debian_64", "Oracle_64", "Linux_64"]
        by_id = {identifier: description for identifier, description in compatible}
        for identifier in preferred:
            if identifier in by_id:
                return identifier
        if compatible:
            return compatible[0][0]
        architecture_label = "ARM64" if architecture == "arm64" else "x86_64"
        raise VBoxError(f"VBoxManage لا يعرض نوع نظام ضيف متوافقًا مع {architecture_label}؛ حدّث VirtualBox أو تحقق من حزمته.")

    def create_vm(self, payload: dict[str, Any]) -> dict[str, Any]:
        host = self.host_info()
        config = validate_vm_config(payload, host)
        if not self.available:
            raise VBoxError("VirtualBox غير متوفر. ثبّت VirtualBox أولًا.")
        existing = {machine["name"] for machine in self.list_vms()}
        if config["name"] in existing:
            raise VBoxError("يوجد جهاز افتراضي بهذا الاسم بالفعل.")

        base_folder = host.default_machine_folder or str(Path.home() / "VirtualBox VMs")
        guest_os_type = self._select_ostype(config["architecture"])
        create_args = ["createvm", "--name", config["name"], "--ostype", guest_os_type, "--register", "--basefolder", base_folder]
        storage_controller = "SCSI" if config["architecture"] == "arm64" else "SATA"
        if config["architecture"] == "arm64":
            storage_args = ["storagectl", config["name"], "--name", storage_controller, "--add", "scsi", "--controller", "VirtioSCSI", "--portcount", "2"]
        else:
            storage_args = ["storagectl", config["name"], "--name", storage_controller, "--add", "sata", "--controller", "IntelAhci", "--portcount", "2"]
        registered = False
        try:
            self._run(create_args)
            registered = True
            modify_args = [
                "modifyvm", config["name"],
                "--memory", str(config["memoryMb"]),
                "--cpus", str(config["vcpuCount"]),
                "--cpu-execution-cap", str(config["cpuExecutionCap"]),
                "--graphicscontroller", "vmsvga",
                "--vram", str(config["vramMb"]),
                "--accelerate-3d", "on" if config["accelerate3d"] else "off",
                "--firmware", "efi",
                "--boot1", "dvd",
                "--boot2", "disk",
                "--nic1", "nat",
                "--nic-type1", "82540EM",
            ]
            if config["architecture"] == "x86_64":
                modify_args.extend(["--hwvirtex", "on", "--nested-paging", "on", "--ioapic", "on"])
            self._run(modify_args)
            self._run(storage_args)
            vm_dir = Path(base_folder) / config["name"]
            disk_path = vm_dir / f"{config['name']}.vdi"
            self._run([
                "createmedium", "disk", "--filename", str(disk_path),
                "--size", str(config["diskSizeGb"] * 1024),
                "--format", "VDI", "--variant", "Standard",
            ], timeout=120)
            self._run([
                "storageattach", config["name"], "--storagectl", storage_controller,
                "--port", "0", "--device", "0", "--type", "hdd", "--medium", str(disk_path),
            ])
            if config["isoPath"]:
                self._run([
                    "storageattach", config["name"], "--storagectl", storage_controller,
                    "--port", "1", "--device", "0", "--type", "dvddrive", "--medium", config["isoPath"],
                ])
        except Exception:
            if registered:
                try:
                    self._run(["unregistervm", config["name"], "--delete"], timeout=60)
                except VBoxError:
                    pass
            raise
        return next((vm for vm in self.list_vms() if vm["name"] == config["name"]), {
            "name": config["name"], "state": "poweroff", "memoryMb": config["memoryMb"],
            "vcpuCount": config["vcpuCount"], "accelerate3d": config["accelerate3d"],
        })

    def start_vm(self, name: str) -> None:
        _validate_vm_name(name)
        self._run(["startvm", name, "--type", "gui"], timeout=60)

    def stop_vm(self, name: str) -> None:
        _validate_vm_name(name)
        # Ask the guest OS to shut down cleanly; never force power off here.
        self._run(["controlvm", name, "acpipowerbutton"], timeout=30)


def _as_int(value: str | None, fallback: int) -> int:
    try:
        return int(value or "")
    except ValueError:
        return fallback


def _validate_vm_name(name: Any) -> str:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,59}", name.strip()):
        raise VBoxError("اسم الآلة مطلوب؛ استخدم أحرفًا إنجليزية أو أرقامًا أو مسافات أو - أو _. حد الاسم 60 حرفًا.")
    return name.strip()


def validate_vm_config(payload: dict[str, Any], host: HostInfo) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise VBoxError("بيانات إنشاء الآلة غير صالحة.")
    name = _validate_vm_name(payload.get("name"))
    architecture = payload.get("architecture")
    if architecture not in {"x86_64", "arm64"}:
        raise VBoxError("المعمارية المختارة غير مدعومة. x64 + ARM64 ليس معمارية جهاز افتراضي في VirtualBox.")
    if architecture != host.host_architecture:
        raise VBoxError(f"هذه الآلة تعمل على {host.host_architecture}؛ يجب أن تطابق معمارية الضيف المضيف.")
    if host.host_architecture not in {"x86_64", "arm64"}:
        raise VBoxError("تعذّر تحديد معمارية مضيف مدعومة لإنشاء جهاز افتراضي.")
    if host.hardware_virtualization is False:
        raise VBoxError("يبدو أن VT-x أو AMD-V غير متاح؛ فعّل ميزة المحاكاة الافتراضية في BIOS/UEFI أو إعدادات النظام.")

    logical_cpu_count = max(1, host.logical_cpu_count)
    max_vcpus = max(1, logical_cpu_count - 1)
    vcpus = _bounded_int(payload.get("vcpuCount", 2), "عدد الأنوية", 1, max_vcpus)
    cpu_cap = _bounded_int(payload.get("cpuExecutionCap", 85), "حد تنفيذ CPU", 1, 100)
    memory_mb = _bounded_int(payload.get("memoryMb", 2048), "الذاكرة", 1024, 131072)
    if host.total_memory_mb is not None:
        recommended_max = max(1024, host.total_memory_mb - 1536)
        if memory_mb > recommended_max:
            raise VBoxError(f"الذاكرة المطلوبة أعلى من الحد المقترح ({recommended_max} MB) الذي يترك مساحة للنظام المضيف.")
    disk_gb = _bounded_int(payload.get("diskSizeGb", 40), "حجم القرص", 8, 4096)
    vram_mb = _bounded_int(payload.get("vramMb", 128), "ذاكرة العرض", 16, 256)
    accelerate3d = payload.get("accelerate3d", True)
    if not isinstance(accelerate3d, bool):
        raise VBoxError("خيار تسريع 3D يجب أن يكون صحيحًا أو خطأ.")
    if accelerate3d and not host.three_d_acceleration_configurable:
        raise VBoxError("لا يمكن تهيئة خيار 3D في هذا الإصدار أو المضيف؛ أوقف الخيار أو حدّث VirtualBox على المضيف.")
    iso_path = payload.get("isoPath", "")
    if not isinstance(iso_path, str) or len(iso_path) > 2048:
        raise VBoxError("مسار ISO غير صالح.")
    iso_path = iso_path.strip()
    if iso_path:
        path = Path(iso_path).expanduser()
        if not path.is_absolute() or not path.is_file() or path.suffix.lower() != ".iso":
            raise VBoxError("أدخل مسارًا مطلقًا إلى ملف ISO موجود بامتداد .iso على هذا الكمبيوتر.")
        iso_path = str(path.resolve())

    return {
        "name": name,
        "architecture": architecture,
        "memoryMb": memory_mb,
        "vcpuCount": vcpus,
        "cpuExecutionCap": cpu_cap,
        "diskSizeGb": disk_gb,
        "vramMb": vram_mb,
        "accelerate3d": accelerate3d,
        "isoPath": iso_path,
    }


def _bounded_int(value: Any, label: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum or value > maximum:
        raise VBoxError(f"{label} يجب أن يكون عددًا صحيحًا بين {minimum} و{maximum}.")
    return value
