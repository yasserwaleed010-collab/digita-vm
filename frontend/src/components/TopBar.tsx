import type { HostInfo } from "../lib/api";

interface TopBarProps {
  host: HostInfo | null;
  onRefresh: () => void;
  onCreate: () => void;
}

export function TopBar({ host, onRefresh, onCreate }: TopBarProps) {
  return (
    <header className="topbar">
      <a className="brand" href="#top" aria-label="Digita VM الصفحة الرئيسية">
        <span className="brand-mark" aria-hidden="true">D</span>
        <span><strong>Digita VM</strong><small>VIRTUAL MACHINE STUDIO</small></span>
      </a>
      <div className="topbar-actions">
        <div className={`connection-pill ${host?.vboxAvailable ? "is-online" : "is-offline"}`}>
          <span className="connection-dot" aria-hidden="true" />
          {host?.vboxAvailable ? `VirtualBox ${host.vboxVersion ?? "متصل"}` : "VirtualBox غير مكتشف"}
        </div>
        <button className="icon-button" onClick={onRefresh} aria-label="تحديث معلومات المضيف" title="تحديث">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 7v5h-5M4 17v-5h5m-4.2-3A8 8 0 0 1 19 7l1 5M4 12l1 5a8 8 0 0 0 14.2-2" /></svg>
        </button>
        <button className="topbar-create" onClick={onCreate} disabled={!host?.vboxAvailable}>إنشاء آلة <span aria-hidden="true">＋</span></button>
      </div>
    </header>
  );
}
