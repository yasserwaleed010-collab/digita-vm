import type { HostInfo } from "../lib/api";

interface HostOverviewProps {
  host: HostInfo;
  machineCount: number;
}

function formatMemory(megabytes: number | null): string {
  if (!megabytes) return "غير معروف";
  return `${(megabytes / 1024).toLocaleString("ar-SA", { maximumFractionDigits: 1 })} GB`;
}

function architectureLabel(architecture: string): string {
  if (architecture === "x86_64") return "x86_64 · Intel / AMD";
  if (architecture === "arm64") return "ARM64 · AArch64";
  return architecture;
}

export function HostOverview({ host, machineCount }: HostOverviewProps) {
  const accelerationLabel = host.hostArchitecture === "arm64"
    ? "مضيف ARM؛ تحقق مختلف"
    : host.hardwareVirtualization === true
      ? "المحاكاة الافتراضية معلنة"
      : host.hardwareVirtualization === false
        ? "VT-x / AMD-V غير ظاهر"
        : "لم تحددها VBoxManage";
  return (
    <section className="overview-section" aria-labelledby="host-overview-title">
      <div className="section-heading">
        <div><p className="eyebrow">الموارد المرصودة للمضيف</p><h2 id="host-overview-title">قدرات هذا الكمبيوتر</h2></div>
        <span className="host-architecture"><span className="mini-orbit" aria-hidden="true">⌘</span>{architectureLabel(host.hostArchitecture)}</span>
      </div>
      {!host.vboxAvailable && (
        <div className="notice notice-warning"><strong>أكمل الربط على جهازك</strong><span>لا يوجد VBoxManage في بيئة التشغيل الحالية. ثبّت VirtualBox وشغّل Digita VM على الكمبيوتر الذي تريد استخدام موارده.</span></div>
      )}
      {host.hardwareVirtualization === false && (
        <div className="notice notice-warning"><strong>التسريع العتادي غير ظاهر</strong><span>تحقق من تفعيل Intel VT-x أو AMD-V في BIOS/UEFI قبل تشغيل آلة 64-bit.</span></div>
      )}
      <div className="resource-grid">
        <article className="resource-card cpu-card">
          <div className="resource-icon cpu-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 1v3m6-3v3M9 20v3m6-3v3M1 9h3m-3 6h3m16-6h3m-3 6h3M10 10h4v4h-4z"/></svg></div>
          <div className="resource-title"><span>المعالج الرقمي</span><span className="resource-state">{accelerationLabel}</span></div>
          <strong className="resource-value">{host.logicalCpuCount} <small>خيطًا منطقيًا</small></strong>
          <p>تُرسل إعدادات vCPU وحدّ التنفيذ إلى VirtualBox؛ ويترك الحد الأقصى خيطًا منطقيًا واحدًا للمضيف.</p>
        </article>
        <article className="resource-card memory-card">
          <div className="resource-icon memory-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="3" y="7" width="18" height="10" rx="2"/><path d="M7 7v10m5-10v10m5-10v10M7 4v3m5-3v3m5-3v3M7 17v3m5-3v3m5-3v3"/></svg></div>
          <div className="resource-title"><span>إجمالي ذاكرة المضيف</span><span className="resource-state">حد تخصيص محافظ</span></div>
          <strong className="resource-value">{formatMemory(host.totalMemoryMb)}</strong>
          <p>الرقم يصف سعة الذاكرة الكلية، وليس الذاكرة الحرة لحظيًا؛ وحدّ التخصيص يترك هامشًا للمضيف.</p>
        </article>
        <article className="resource-card gpu-card">
          <div className="resource-icon gpu-icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M3 8h15a3 3 0 0 1 3 3v5H6a3 3 0 0 1-3-3V8Z"/><path d="M7 12h6m-4-4V5h6v3m2 8v3m3-3v3M6 16v3"/><circle cx="17" cy="12" r="1"/></svg></div>
          <div className="resource-title"><span>بطاقة الرسوم في المضيف</span><span className="resource-state">{host.graphics.threeDAccelerationConfigurable ? "يمكن تهيئة خيار 3D" : "تهيئة 3D غير متاحة"}</span></div>
          <strong className="resource-value gpu-value">{host.gpuDevices[0] ?? "طراز البطاقة غير مكتشف"} <small>معلومة فقط</small></strong>
          <div className="gpu-capability"><span>يتطلب Guest Additions وضيفًا وتعريفًا مدعومين</span></div>
          <p>{host.gpuDevices.length > 1 ? `وبطاقة أخرى: ${host.gpuDevices.slice(1).join("، ")} — ` : ""}{host.graphics.note}</p>
        </article>
      </div>
      <div className="host-summary"><span><i className="summary-dot"/> {machineCount} آلة مسجّلة</span><span>{host.defaultMachineFolder ?? "مجلد الآلات الافتراضي غير متاح"}</span><span>{host.vboxAvailable ? `الإصدار ${host.vboxVersion ?? "غير معروف"}` : "بانتظار تثبيت VirtualBox"}</span></div>
    </section>
  );
}
