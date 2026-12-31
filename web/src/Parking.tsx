import { useEffect, useState } from "react";
import { request } from "./api.ts";

type Session = { id: number; plate: string; time_in: string | null; time_out: string | null; fee: number | null };
type Dashboard = { open_count: number; unmatched_count: number; entries_today: number; exits_today: number; revenue_today: number; capacity: number | null; capacity_note: string };
type GateResult = { id: number; plate: string; fee: number | null; time_in: string | null };

export function Parking() {
  const [state, setState] = useState<"open" | "closed" | "unmatched">("open");
  const [plate, setPlate] = useState("");
  const [dashboard, setDashboard] = useState<Dashboard>();
  const [sessions, setSessions] = useState<Session[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const [summary, rows] = await Promise.all([
        request<Dashboard>("/parking/dashboard"), request<Session[]>(`/parking/sessions?state=${state}`),
      ]);
      setDashboard(summary); setSessions(rows); setError("");
    } catch (e) { setError((e as Error).message); }
  }
  useEffect(() => { load(); }, [state]);

  async function gate(action: "entry" | "exit") {
    setBusy(true); setError(""); setMessage("");
    try {
      const result = await request<GateResult>(`/parking/${action}`, { method: "POST", body: JSON.stringify({ plate }) });
      setMessage(action === "entry" ? `Đã ghi nhận xe ${result.plate} vào bãi.` : result.time_in ? `Đã ghi nhận xe ${result.plate} ra bãi. Phí: ${(result.fee ?? 0).toLocaleString("vi-VN")} đ.` : `Xe ${result.plate} không có lượt vào. Đã chuyển sang mục “Cần xử lý”, chưa tính phí.`);
      setPlate(""); await load();
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  return <section>
    <h1>Quản lý bãi xe</h1>
    {dashboard && <div className="metric-grid">
      <div><small>Xe đang gửi</small><strong>{dashboard.open_count}</strong></div>
      <div><small>Lượt vào hôm nay</small><strong>{dashboard.entries_today}</strong></div>
      <div><small>Lượt ra hôm nay</small><strong>{dashboard.exits_today}</strong></div>
      <div><small>Doanh thu hôm nay</small><strong>{dashboard.revenue_today.toLocaleString("vi-VN")} đ</strong></div>
    </div>}
    <small>{dashboard?.capacity_note ?? ""}</small>
    <div className="upload">
      <h2>Ghi nhận xe vào / ra</h2>
      <label>Biển số xe<input value={plate} onChange={e => setPlate(e.target.value.toUpperCase())} placeholder="Ví dụ: 30A12345" /></label>
      <div className="actions"><button disabled={busy || !plate.trim()} onClick={() => gate("entry")}>Xe vào</button>
        <button disabled={busy || !plate.trim()} onClick={() => gate("exit")}>Xe ra</button></div>
    </div>
    {message && <p role="status">{message}</p>}{error && <p role="alert" className="error">{error}</p>}
    <div className="actions"><h2>Lịch sử lượt xe</h2><select value={state} onChange={e => setState(e.target.value as typeof state)}>
      <option value="open">Đang gửi</option><option value="closed">Đã ra</option><option value="unmatched">Cần xử lý</option>
    </select><button className="link" onClick={load}>Làm mới</button></div>
    <ul className="history">{sessions.map(s => <li key={s.id}><div><strong>{s.plate}</strong>
      <small>Vào: {s.time_in ? new Date(s.time_in).toLocaleString("vi-VN") : "Thiếu lượt vào"}</small>
      <small>Ra: {s.time_out ? new Date(s.time_out).toLocaleString("vi-VN") : "Chưa ra"}</small>
      </div><strong>{s.fee == null ? "—" : `${s.fee.toLocaleString("vi-VN")} đ`}</strong></li>)}</ul>
    {!sessions.length && <p>Chưa có lượt xe trong nhóm này.</p>}
  </section>;
}
