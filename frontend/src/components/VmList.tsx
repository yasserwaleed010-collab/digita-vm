import type { VirtualMachine } from "../lib/api";

interface VmListProps {
  machines: VirtualMachine[];
  busy: boolean;
  onAction: (name: string, action: "start" | "stop") => void;
}

function isRunning(state: string | undefined): boolean {
  return state?.toLowerCase() === "running";
}

function stateLabel(state: string | undefined): string {
  if (isRunning(state)) return "تعمل";
  if (state?.toLowerCase() === "poweroff") return "متوقفة";
  return state ?? "الحالة غير معروفة";
}

export function VmList({ machines, busy, onAction }: VmListProps) {
  return (
    <section className="machines-section" aria-labelledby="machines-title">
      <div className="section-heading">
        <div><p className="eyebrow">إدارة وتشغيل</p><h2 id="machines-title">أجهزتي الافتراضية <span className="count-chip">{machines.length}</span></h2></div>
        <span className="list-caption">تُحدّث الحالة تلقائيًا</span>
      </div>
      {machines.length === 0 ? (
        <div className="empty-state">
          <div className="empty-graphic" aria-hidden="true"><span/><span/><span/></div>
          <h3>ابدأ بأول آلة افتراضية</h3>
          <p>أنشئ جهازًا على معمارية المضيف، وحدد الذاكرة والمعالج والقرص. لا يتم تجاوز موارد الكمبيوتر الفعلية.</p>
        </div>
      ) : (
        <div className="machine-grid">
          {machines.map((machine) => {
            const running = isRunning(machine.state);
            return (
              <article className="machine-card" key={machine.uuid ?? machine.name}>
                <div className="machine-card-top">
                  <div className="machine-avatar" aria-hidden="true">{machine.name.slice(0, 1).toUpperCase()}</div>
                  <span className={`machine-status ${running ? "status-running" : "status-stopped"}`}><i/> {stateLabel(machine.state)}</span>
                </div>
                <h3>{machine.name}</h3>
                <p className="machine-subtitle">{machine.osType ?? "ضيف افتراضي"} <span>·</span> {machine.graphicsController ?? "VMSVGA"}</p>
                <div className="machine-specs">
                  <span><b>{machine.vcpuCount ?? "—"}</b> vCPU</span>
                  <span><b>{machine.memoryMb ? `${(machine.memoryMb / 1024).toLocaleString("ar-SA")} GB` : "—"}</b> RAM</span>
                  <span><b>{machine.accelerate3d ? "مفعّل" : "متوقف"}</b> 3D</span>
                </div>
                <button className={running ? "machine-action stop-action" : "machine-action start-action"} disabled={busy} onClick={() => onAction(machine.name, running ? "stop" : "start")}>
                  <span aria-hidden="true">{running ? "■" : "▶"}</span>{running ? "إيقاف آمن" : "تشغيل"}
                </button>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
