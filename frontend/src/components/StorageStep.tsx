interface StorageSettings {
  diskSizeGb: number;
  isoPath: string;
  accelerate3d: boolean;
  vramMb: number;
}

interface StorageStepProps extends StorageSettings {
  graphicsConfigurable: boolean;
  graphicsNote: string;
  onChange: (patch: Partial<StorageSettings>) => void;
}

export function StorageStep({ diskSizeGb, isoPath, accelerate3d, vramMb, graphicsConfigurable, graphicsNote, onChange }: StorageStepProps) {
  return (
    <div className="form-step">
      <div className="step-intro"><span className="step-number">03</span><div><h3>الرسوم والتخزين</h3><p>استخدم إمكانات المضيف بدل مواصفات GPU مختلقة.</p></div></div>
      <div className="gpu-config-card">
        <div className="gpu-config-head"><span className="gpu-config-icon" aria-hidden="true">▦</span><div><strong>تهيئة خيار 3D في VirtualBox</strong><small>المتحكم الافتراضي: VMSVGA — دون تمرير بطاقة PCI</small></div><label className="switch"><input type="checkbox" checked={accelerate3d} disabled={!graphicsConfigurable} onChange={(event) => onChange({ accelerate3d: event.target.checked })} /><span/></label></div>
        <p>{graphicsConfigurable ? graphicsNote : "لا يمكن تهيئة خيار 3D بهذا الإصدار أو المضيف؛ اتركه متوقفًا."}</p>
        <div className="gpu-config-foot"><span>يتطلب Guest Additions وتعريفًا متوافقًا داخل الضيف.</span><span>ذاكرة عرض افتراضية <select value={vramMb} onChange={(event) => onChange({ vramMb: Number(event.target.value) })} aria-label="ذاكرة العرض"><option value={64}>64 MB</option><option value={128}>128 MB</option><option value={256}>256 MB</option></select></span></div>
        <div className="inline-info gpu-limit"><strong>مهم للألعاب</strong><span>هذا يطلب من VirtualBox تفعيل إعداد 3D؛ ولا يثبت عمله حتى تثبيت Guest Additions واستخدام ضيف مدعوم. لا ينشئ GPU مستقلة أو TFLOPS/ترددًا قابلًا للتحديد، ولا يضمن تشغيل ألعاب PC داخل VM على ARM.</span></div>
      </div>
      <div className="storage-fields">
        <div><label className="field-label" htmlFor="disk-size">قرص افتراضي VDI</label><div className="input-with-unit"><input id="disk-size" className="text-field" type="number" min={8} max={4096} step={8} value={diskSizeGb} onChange={(event) => onChange({ diskSizeGb: Number(event.target.value) })}/><span>GB</span></div><span className="field-hint">قرص ديناميكي؛ يشغل المساحة بحسب البيانات حتى الحد المحدد.</span></div>
        <div><label className="field-label" htmlFor="iso-path">مسار ملف ISO (اختياري)</label><input id="iso-path" className="text-field" value={isoPath} onChange={(event) => onChange({ isoPath: event.target.value })} placeholder="C:\\isos\\linux.iso أو /home/user/linux.iso"/><span className="field-hint">اكتب مسار الملف المحلي على الكمبيوتر الذي يشغّل Digita VM.</span></div>
      </div>
    </div>
  );
}
