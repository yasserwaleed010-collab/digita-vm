import type { HostInfo } from "../lib/api";

interface ArchitectureStepProps {
  host: HostInfo;
  name: string;
  architecture: "x86_64" | "arm64" | "x64_arm64";
  onNameChange: (name: string) => void;
  onArchitectureChange: (architecture: "x86_64" | "arm64" | "x64_arm64") => void;
}

export function ArchitectureStep({ host, name, architecture, onNameChange, onArchitectureChange }: ArchitectureStepProps) {
  return (
    <div className="form-step">
      <div className="step-intro"><span className="step-number">01</span><div><h3>هوية ومعمارية الجهاز</h3><p>VirtualBox يعتمد معمارية المضيف؛ لا يترجم تعليمات x86 إلى ARM داخل الآلة.</p></div></div>
      <label className="field-label" htmlFor="vm-name">اسم الآلة</label>
      <input id="vm-name" className="text-field" value={name} onChange={(event) => onNameChange(event.target.value)} placeholder="مثال: Android-Lab" maxLength={60} autoFocus />
      <span className="field-hint">أحرف إنجليزية وأرقام ومسافات وشرطة فقط؛ يمكنك تغييره لاحقًا.</span>
      <fieldset className="architecture-fieldset">
        <legend className="field-label">معمارية الضيف</legend>
        <div className="architecture-options">
          {host.architectures.map((option) => (
            <label className={`architecture-option ${architecture === option.id ? "selected" : ""} ${!option.supported ? "disabled-option" : ""}`} key={option.id}>
              <input type="radio" name="architecture" value={option.id} checked={architecture === option.id} disabled={!option.supported} onChange={() => onArchitectureChange(option.id)} />
              <span className="arch-radio" aria-hidden="true"/>
              <span className="arch-copy"><strong>{option.label}</strong><small>{option.supported ? "متوافق مع المضيف الحالي" : option.reason}</small></span>
              {option.supported && <span className="native-tag">أصلي</span>}
            </label>
          ))}
        </div>
      </fieldset>
      {host.hostArchitecture === "arm64" && <div className="inline-info"><strong>ألعاب PC على ARM</strong><span>Windows ARM قد يترجم بعض تطبيقات x86 داخل النظام الضيف، لكن توافق كل لعبة وأداؤها يعتمدان على اللعبة وتعريفات الرسوم؛ VirtualBox لا يشغّل آلة x86 على مضيف ARM.</span></div>}
    </div>
  );
}
