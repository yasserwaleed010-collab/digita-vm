import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, type HostInfo, type VirtualMachine } from "./lib/api";
import { CreateVmDialog } from "./components/CreateVmDialog";
import { HostOverview } from "./components/HostOverview";
import { TopBar } from "./components/TopBar";
import { VmList } from "./components/VmList";

export default function App() {
  const [host, setHost] = useState<HostInfo | null>(null);
  const [machines, setMachines] = useState<VirtualMachine[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [errorTitle, setErrorTitle] = useState("تعذّر تنفيذ الطلب");
  const [busy, setBusy] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const hostRef = useRef<HostInfo | null>(null);

  const refresh = useCallback(async (loadHost = false) => {
    try {
      const [hostInfo, machineList] = await Promise.all([
        loadHost || !hostRef.current ? api.host() : Promise.resolve(hostRef.current),
        api.machines(),
      ]);
      hostRef.current = hostInfo;
      setHost(hostInfo);
      setMachines(machineList.items);
      setError(null);
      return true;
    } catch (cause: unknown) {
      setErrorTitle("تعذّر تحديث البيانات");
      setError(cause instanceof ApiError ? cause.message : "تعذّر تحميل بيانات VirtualBox.");
      return false;
    }
  }, []);

  useEffect(() => {
    void refresh(true);
    const timer = window.setInterval(() => void refresh(false), 12_000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const handleAction = async (name: string, action: "start" | "stop") => {
    setBusy(true);
    setErrorTitle("تعذّر تنفيذ الإجراء");
    setError(null);
    try {
      if (action === "start") await api.startMachine(name);
      else await api.stopMachine(name);
      await refresh();
    } catch (cause: unknown) {
      setError(cause instanceof ApiError ? cause.message : "فشل تنفيذ الإجراء.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreate = async (payload: Parameters<typeof api.createMachine>[0]) => {
    setBusy(true);
    setError(null);
    try {
      await api.createMachine(payload);
      setDialogOpen(false);
      const refreshed = await refresh();
      if (!refreshed) {
        setErrorTitle("تم إنشاء الآلة");
        setError("تم إنشاء الآلة الافتراضية، لكن تعذّر تحديث القائمة. استخدم زر التحديث؛ لا تُعد إنشاءها.");
      }
    } catch (cause: unknown) {
      throw cause;
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="app-shell">
      <TopBar host={host} onRefresh={() => void refresh(true)} onCreate={() => setDialogOpen(true)} />
      <section className="page-content">
        <div className="page-intro">
          <div>
            <p className="eyebrow">مركز التحكم المحلي</p>
            <h1>مساحة الآلات الافتراضية</h1>
            <p className="intro-copy">يطبّق VirtualBox إعدادات vCPU وRAM والقرص؛ وخيار 3D مشروط بدعم المضيف والضيف.</p>
          </div>
          <button className="primary-button" onClick={() => setDialogOpen(true)} disabled={!host?.vboxAvailable}>
            <span aria-hidden="true">＋</span> إنشاء جهاز افتراضي
          </button>
        </div>
        {error && <div className="notice notice-error" role="alert"><strong>{errorTitle}</strong><span>{error}</span></div>}
        {host ? <HostOverview host={host} machineCount={machines.length} /> : <div className="loading-card">جارٍ قراءة عتاد المضيف وVirtualBox…</div>}
        <VmList machines={machines} busy={busy} onAction={handleAction} />
        {dialogOpen && host && <CreateVmDialog host={host} busy={busy} onClose={() => setDialogOpen(false)} onCreate={handleCreate} />}
      </section>
      <footer className="app-footer"><span>Digita VM</span><span>يعمل محليًا على هذا الكمبيوتر • لا تُرسل إعدادات الآلات إلى خادم خارجي</span></footer>
    </main>
  );
}
