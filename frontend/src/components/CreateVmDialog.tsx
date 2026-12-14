import { useState, type MouseEvent } from "react";
import type { CreateVmPayload, HostInfo } from "../lib/api";
import { ArchitectureStep } from "./ArchitectureStep";
import { PerformanceStep, type PerformanceSettings } from "./PerformanceStep";
import { StorageStep } from "./StorageStep";

interface CreateVmDialogProps {
  host: HostInfo;
  busy: boolean;
  onClose: () => void;
  onCreate: (payload: CreateVmPayload) => Promise<void>;
}

const STEPS = ["النظام", "الأداء", "الرسوم والقرص"];

export function CreateVmDialog({ host, busy, onClose, onCreate }: CreateVmDialogProps) {
  const [step, setStep] = useState(0);
  const [name, setName] = useState("Linux-Lab");
  const [architecture, setArchitecture] = useState<"x86_64" | "arm64" | "x64_arm64">(host.hostArchitecture === "arm64" ? "arm64" : "x86_64");
  const [performance, setPerformance] = useState<PerformanceSettings>({
    vcpuCount: Math.min(2, Math.max(1, host.logicalCpuCount - 1)),
    cpuExecutionCap: 85,
    memoryMb: Math.min(4096, Math.max(1024, (host.totalMemoryMb ?? 8192) - 1536)),
  });
  const [diskSizeGb, setDiskSizeGb] = useState(48);
  const [isoPath, setIsoPath] = useState("");
  const [accelerate3d, setAccelerate3d] = useState(false);
  const [vramMb, setVramMb] = useState(128);
  const [formError, setFormError] = useState<string | null>(null);
  const nativeChoice = host.architectures.find((option) => option.id === architecture);
  const canCreate = Boolean(nativeChoice?.supported) && host.vboxAvailable && host.hardwareVirtualization !== false;

  const closeOnBackdrop = (event: MouseEvent<HTMLDivElement>) => {
    if (event.target === event.currentTarget && !busy) onClose();
  };

  const submit = async () => {
    setFormError(null);
    try {
      await onCreate({
        name,
        architecture,
        ...performance,
        diskSizeGb,
        vramMb,
        accelerate3d,
        isoPath,
      });
    } catch (cause: unknown) {
      setFormError(cause instanceof Error ? cause.message : "تعذّر إنشاء الجهاز الافتراضي.");
    }
  };

  return (
    <div className="dialog-backdrop" onMouseDown={closeOnBackdrop}>
      <section className="create-dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title">
        <header className="dialog-header">
          <div><p className="eyebrow">معالج إعداد جديد</p><h2 id="dialog-title">إنشاء جهاز افتراضي</h2></div>
          <button className="dialog-close" onClick={onClose} disabled={busy} aria-label="إغلاق">×</button>
        </header>
        <div className="step-progress" aria-label={`الخطوة ${step + 1} من ${STEPS.length}`}>
          {STEPS.map((label, index) => <div className={`step-marker ${index === step ? "active" : ""} ${index < step ? "complete" : ""}`} key={label}><span>{index < step ? "✓" : `0${index + 1}`}</span><small>{label}</small></div>)}
        </div>
        {step === 0 && <ArchitectureStep host={host} name={name} architecture={architecture} onNameChange={setName} onArchitectureChange={setArchitecture} />}
        {step === 1 && <PerformanceStep host={host} value={performance} onChange={setPerformance} />}
        {step === 2 && <StorageStep diskSizeGb={diskSizeGb} isoPath={isoPath} accelerate3d={accelerate3d} vramMb={vramMb} graphicsConfigurable={host.graphics.threeDAccelerationConfigurable} graphicsNote={host.graphics.note} onChange={(patch) => {
          if (patch.diskSizeGb !== undefined) setDiskSizeGb(patch.diskSizeGb);
          if (patch.isoPath !== undefined) setIsoPath(patch.isoPath);
          if (patch.accelerate3d !== undefined) setAccelerate3d(patch.accelerate3d);
          if (patch.vramMb !== undefined) setVramMb(patch.vramMb);
        }} />}
        {formError && <div className="notice notice-error dialog-error" role="alert"><strong>تعذّر إنشاء الآلة</strong><span>{formError}</span></div>}
        <footer className="dialog-footer">
          <button className="secondary-button" onClick={() => step === 0 ? onClose() : setStep(step - 1)} disabled={busy}>{step === 0 ? "إلغاء" : "رجوع"}</button>
          {step < STEPS.length - 1 ? (
            <button className="primary-button" onClick={() => setStep(step + 1)} disabled={step === 0 && (!name.trim() || !nativeChoice?.supported)}>متابعة <span aria-hidden="true">←</span></button>
          ) : (
            <button className="primary-button" onClick={() => void submit()} disabled={busy || !canCreate || diskSizeGb < 8 || diskSizeGb > 4096}>
              {busy ? "جارٍ الإنشاء…" : "إنشاء الآلة"}
            </button>
          )}
        </footer>
        {!host.vboxAvailable && <p className="dialog-blocker">شغّل هذا التطبيق على كمبيوتر مثبت عليه VirtualBox ليتم تنفيذ الإعدادات فعليًا.</p>}
        {host.hardwareVirtualization === false && <p className="dialog-blocker">يجب تفعيل VT-x أو AMD-V قبل إنشاء الآلة.</p>}
      </section>
    </div>
  );
}
