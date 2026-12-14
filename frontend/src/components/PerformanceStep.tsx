import type { HostInfo } from "../lib/api";

export interface PerformanceSettings {
  vcpuCount: number;
  cpuExecutionCap: number;
  memoryMb: number;
}

interface PerformanceStepProps {
  host: HostInfo;
  value: PerformanceSettings;
  onChange: (next: PerformanceSettings) => void;
}

export function PerformanceStep({ host, value, onChange }: PerformanceStepProps) {
  const maxVcpu = Math.max(1, host.logicalCpuCount - 1);
  const maxMemory = host.totalMemoryMb ? Math.max(1024, host.totalMemoryMb - 1536) : 32768;
  const setProfile = (profile: "balanced" | "compile") => {
    onChange(profile === "balanced"
      ? { vcpuCount: Math.min(2, maxVcpu), cpuExecutionCap: 85, memoryMb: Math.min(4096, maxMemory) }
      : { vcpuCount: Math.min(8, maxVcpu), cpuExecutionCap: 100, memoryMb: Math.min(8192, maxMemory) });
  };
  return (
    <div className="form-step">
      <div className="step-intro"><span className="step-number">02</span><div><h3>المعالج والذاكرة</h3><p>هذه القيم تُطبّق على VM عبر VBoxManage وتبقى ضمن موارد المضيف.</p></div></div>
      <div className="profile-row">
        <button type="button" className="profile-card" onClick={() => setProfile("balanced")}><span className="profile-icon">◌</span><span><strong>متوازن</strong><small>نواتان وحد تنفيذ 85% لتخفيف الضغط على المضيف</small></span></button>
        <button type="button" className="profile-card" onClick={() => setProfile("compile")}><span className="profile-icon compile-icon">↗</span><span><strong>تجميع أسرع</strong><small>حتى 8 vCPU و100% من الحصة حسب المتاح</small></span></button>
      </div>
      <div className="slider-field">
        <div className="slider-heading"><label htmlFor="vcpu-count">الأنوية الافتراضية</label><output>{value.vcpuCount} <small>/ {maxVcpu} حدّ للمضيف</small></output></div>
        <input id="vcpu-count" type="range" min={1} max={maxVcpu} step={1} value={value.vcpuCount} onChange={(event) => onChange({ ...value, vcpuCount: Number(event.target.value) })} />
        <p>عدد الأنوية التي يراها نظام الضيف؛ ليس ترددًا ثابتًا بالـ GHz.</p>
      </div>
      <div className="slider-field">
        <div className="slider-heading"><label htmlFor="cpu-cap">حصة وقت المعالج</label><output>{value.cpuExecutionCap}%</output></div>
        <input id="cpu-cap" type="range" min={25} max={100} step={5} value={value.cpuExecutionCap} onChange={(event) => onChange({ ...value, cpuExecutionCap: Number(event.target.value) })} />
        <p>يحدد سقف وقت تشغيل vCPU في VirtualBox؛ خفضه يقلل الضغط وقد يطيل وقت التجميع.</p>
      </div>
      <div className="slider-field">
        <div className="slider-heading"><label htmlFor="memory-size">ذاكرة RAM للضيف</label><output>{(value.memoryMb / 1024).toLocaleString("ar-SA", { maximumFractionDigits: 1 })} GB</output></div>
        <input id="memory-size" type="range" min={1024} max={maxMemory} step={512} value={Math.min(value.memoryMb, maxMemory)} onChange={(event) => onChange({ ...value, memoryMb: Number(event.target.value) })} />
        <p>حدّنا المقترح يترك 1.5 GB على الأقل للنظام المضيف.</p>
      </div>
    </div>
  );
}
