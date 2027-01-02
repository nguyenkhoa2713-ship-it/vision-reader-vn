import { type FormEvent, useEffect, useState } from "react";
import { fetchBlob, request } from "./api.ts";
import { Photos } from "./Photos.tsx";
import { Passes } from "./Passes.tsx";

type Session = { id: number; plate: string; time_in: string | null; time_out: string | null; fee: number | null; photos: string[] };
type Dashboard = { open_count: number; unmatched_count: number; entries_today: number; exits_today: number; revenue_today: number; capacity: number | null; capacity_note: string };
type Config = { free_minutes: number; block_minutes: number; price_per_block: number; overnight_fee: number; daily_max: number; capacity: number };
const fields: [keyof Config, string, number, number][] = [
  ["free_minutes", "Số phút miễn phí", 0, 1440],
  ["block_minutes", "Độ dài một lượt tính tiền (phút)", 1, 10080],
  ["price_per_block", "Giá mỗi lượt (đồng)", 0, 10000000],
  ["overnight_fee", "Phụ thu mỗi đêm (0: không thu)", 0, 10000000],
  ["daily_max", "Tối đa mỗi 24 giờ (0: không giới hạn)", 0, 10000000],
  ["capacity", "Sức chứa bãi, số chỗ (0: không giới hạn)", 0, 100000],
];
type Block = { plate: string; reason: string };
type GateResult = { id: number; plate: string; fee: number | null; time_in: string | null; photos: string[] };

export function Parking() {
  const [state, setState] = useState<"open" | "closed" | "unmatched">("open");
  const [plate, setPlate] = useState("");
  const [dashboard, setDashboard] = useState<Dashboard>();
  const [sessions, setSessions] = useState<Session[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState<string>(); // nhóm lượt xe đã tải xong

  async function load() {
    try {
      const [summary, rows] = await Promise.all([
        request<Dashboard>("/parking/dashboard"), request<Session[]>(`/parking/sessions?state=${state}`),
      ]);
      setDashboard(summary); setSessions(rows); setLoaded(state); setError("");
    } catch (e) { setError((e as Error).message); }
  }
  useEffect(() => { load(); }, [state]);

  const [editing, setEditing] = useState<{ id: number; plate: string }>();
  const [deleting, setDeleting] = useState<number>();
  const [config, setConfig] = useState<Config>();
  useEffect(() => { request<Config>("/parking/config").then(setConfig, (e: Error) => setError(e.message)); }, []);

  async function run(work: () => Promise<string>) {
    setBusy(true); setError(""); setMessage("");
    try { const done = await work(); await load(); setMessage(done); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  const savePlate = () => run(async () => {
    await request(`/parking/sessions/${editing!.id}`, { method: "PATCH", body: JSON.stringify({ plate: editing!.plate }) });
    setEditing(undefined);
    return "Đã sửa biển số.";
  });
  const remove = (id: number) => run(async () => {
    await request(`/parking/sessions/${id}`, { method: "DELETE" });
    setDeleting(undefined);
    return "Đã xóa lượt thiếu giờ vào.";
  });
  function saveConfig(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    run(async () => {
      await request("/parking/config", { method: "PUT", body: JSON.stringify(config) });
      return "Đã lưu giá gửi xe.";
    });
  }

  const [blocks, setBlocks] = useState<Block[]>([]);
  const [block, setBlock] = useState({ plate: "", reason: "" });
  const loadBlocks = () => request<Block[]>("/parking/blocks").then(setBlocks);
  useEffect(() => { loadBlocks().catch((e: Error) => setError(e.message)); }, []);
  const removeBlock = (value: string) => run(async () => {
    await request(`/parking/blocks/${value}`, { method: "DELETE" });
    await loadBlocks();
    return `Đã gỡ chặn biển ${value}.`;
  });
  function addBlock(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    run(async () => {
      const added = await request<Block>("/parking/blocks", { method: "PUT", body: JSON.stringify(block) });
      await loadBlocks();
      setBlock({ plate: "", reason: "" });
      return `Đã chặn biển ${added.plate}.`;
    });
  }

  const [photo, setPhoto] = useState<File>();
  const [viewing, setViewing] = useState<{ id: number; plate: string; photos: string[] }>();

  // đọc biển từ ảnh để điền sẵn; người trực vẫn phải tự bấm Xe vào / Xe ra
  async function readPhoto(file: File) {
    setPlate(""); setPhoto(file); setViewing(undefined);
    await run(async () => {
      const body = new FormData();
      body.append("file", file);
      const { items } = await request<{ items: { plate: string; confidence: number | null }[] }>("/plate/recognize", { method: "POST", body });
      const best = items.filter(i => i.plate).sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0))[0];
      if (!best) throw new Error("Không đọc được biển số trong ảnh. Hãy chụp lại hoặc gõ tay.");
      setPlate(best.plate.toUpperCase().replace(/[^A-Z0-9]/g, ""));
      const unsure = (best.confidence ?? 0) < 0.6 ? " Độ tin cậy thấp, cần kiểm tra kỹ." : items.length > 1 ? " Ảnh có nhiều biển, hãy kiểm tra đúng xe." : "";
      return `Đọc được ${best.plate}. So lại với xe rồi bấm Xe vào hoặc Xe ra.${unsure}`;
    });
  }

  async function gate(action: "entry" | "exit") {
    setBusy(true); setError(""); setMessage(""); setViewing(undefined);
    try {
      const result = await request<GateResult>(`/parking/${action}`, { method: "POST", body: JSON.stringify({ plate }) });
      setMessage(action === "entry" ? `Đã ghi nhận xe ${result.plate} vào bãi.` : result.time_in ? `Đã ghi nhận xe ${result.plate} ra bãi. Phí: ${(result.fee ?? 0).toLocaleString("vi-VN")} đ.` : `Xe ${result.plate} không có lượt vào. Đã chuyển sang mục “Cần xử lý”, chưa tính phí.`);
      setPlate(""); setPhoto(undefined);
      let saved = result.photos;
      const side = action === "entry" ? "in" : "out";
      let failed = "";
      if (photo && !saved.includes(side)) {
        const body = new FormData();
        body.append("file", photo);
        try {
          await request(`/parking/sessions/${result.id}/photo/${side}`, { method: "PUT", body });
          saved = [...saved, side];
        } catch (e) { failed = `Lượt xe đã ghi nhận nhưng chưa lưu được ảnh: ${(e as Error).message}`; }
      }
      // xe ra: hiện ảnh để người trực đối chiếu
      if (action === "exit" && saved.length) setViewing({ id: result.id, plate: result.plate, photos: saved });
      await load();
      if (failed) setError(failed);
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  return <section>
    <h1>Quản lý bãi xe</h1>
    {!dashboard && !error && <div className="skeleton" role="status" aria-label="Đang tải bãi xe" />}
    {dashboard && <div className="metric-grid">
      <div><small>Xe đang gửi</small><strong>{dashboard.open_count}</strong></div>
      <div><small>Lượt vào hôm nay</small><strong>{dashboard.entries_today}</strong></div>
      <div><small>Lượt ra hôm nay</small><strong>{dashboard.exits_today}</strong></div>
      <div><small>Doanh thu hôm nay</small><strong>{dashboard.revenue_today.toLocaleString("vi-VN")} đ</strong></div>
    </div>}
    <small>{dashboard?.capacity_note ?? ""}</small>
    <div className="upload">
      <h2>Ghi nhận xe vào / ra</h2>
      <label>Chụp hoặc chọn ảnh biển số
        <input type="file" accept="image/jpeg,image/png" disabled={busy}
          onChange={e => { const file = e.target.files?.[0]; e.target.value = ""; if (file) readPhoto(file); }} />
      </label>
      {photo && <small>Ảnh “{photo.name}” sẽ được lưu cùng lượt xe. <button type="button" className="link" disabled={busy} onClick={() => setPhoto(undefined)}>Bỏ ảnh</button></small>}
      <label>Biển số xe<input value={plate} onChange={e => setPlate(e.target.value.toUpperCase())} placeholder="Ví dụ: 30A12345" /></label>
      <div className="actions"><button disabled={busy || !plate.trim()} onClick={() => gate("entry")}>Xe vào</button>
        <button disabled={busy || !plate.trim()} onClick={() => gate("exit")}>Xe ra</button></div>
    </div>
    {message && <p role="status">{message}</p>}{error && <p role="alert" className="error">{error}</p>}
    {viewing && <Photos key={`${viewing.id}-${viewing.photos.join()}`} session={viewing} load={fetchBlob} onClose={() => setViewing(undefined)} />}
    <div className="actions"><h2>Lịch sử lượt xe</h2><select value={state} onChange={e => setState(e.target.value as typeof state)}>
      <option value="open">Đang gửi</option><option value="closed">Đã ra</option><option value="unmatched">Cần xử lý</option>
    </select><button className="link" onClick={load}>Làm mới</button></div>
    <ul className="history">{loaded === state && sessions.map(s => <li key={s.id}><div><strong>{s.plate}</strong>
      <small>Vào: {s.time_in ? new Date(s.time_in).toLocaleString("vi-VN") : "Thiếu lượt vào"}</small>
      <small>Ra: {s.time_out ? new Date(s.time_out).toLocaleString("vi-VN") : "Chưa ra"}</small>
      </div><strong>{s.fee == null ? "—" : `${s.fee.toLocaleString("vi-VN")} đ`}</strong>
      <div className="actions row-tools">
        {editing?.id === s.id ? <>
          <input aria-label="Biển số đúng" value={editing.plate} onChange={e => setEditing({ id: s.id, plate: e.target.value.toUpperCase() })} />
          <button disabled={busy || !editing.plate.trim()} onClick={savePlate}>Lưu</button>
          <button className="link" onClick={() => setEditing(undefined)}>Hủy</button>
        </> : deleting === s.id ? <>
          <button className="danger" disabled={busy} onClick={() => remove(s.id)}>Xóa hẳn</button>
          <button className="link" onClick={() => setDeleting(undefined)}>Giữ lại</button>
        </> : <>
          <button className="link" onClick={() => { setEditing({ id: s.id, plate: s.plate }); setDeleting(undefined); }}>Sửa biển</button>
          {s.photos.length > 0 && <button className="link" onClick={() => { setViewing(s); document.querySelector("h1")?.scrollIntoView(); }}>Xem ảnh</button>}
          {!s.time_in && <button className="link" onClick={() => { setDeleting(s.id); setEditing(undefined); }}>Xóa</button>}
        </>}
      </div></li>)}</ul>
    {loaded === state ? !sessions.length && <p>Chưa có lượt xe trong nhóm này.</p> : !error && <div className="skeleton" role="status" aria-label="Đang tải lượt xe" />}
    <details className="group"><summary>Giá gửi xe</summary>
    {config ? <form className="upload" onSubmit={saveConfig}>
      <div className="field-grid">{fields.map(([key, label, min, max]) => <label key={key}>{label}
        <input type="number" required min={min} max={max} value={Number.isNaN(config[key]) ? "" : config[key]}
          onChange={e => setConfig({ ...config, [key]: e.target.valueAsNumber })} />
      </label>)}</div>
      <small>Phụ thu tính mỗi lần xe gửi qua 0 giờ và cộng thêm ngoài mức tối đa.</small>
      <button disabled={busy}>Lưu giá</button>
    </form> : <p className="upload">{error ? "Chưa tải được bảng giá." : "Đang tải…"}</p>}
    </details>
    <details className="group"><summary>Vé tháng</summary>
    <Passes />
    </details>
    <details className="group"><summary>Danh sách chặn</summary>
    <form className="upload" onSubmit={addBlock}>
      <div className="field-grid">
        <label>Biển số cần chặn<input required value={block.plate} onChange={e => setBlock({ ...block, plate: e.target.value.toUpperCase() })} /></label>
        <label>Lý do (không bắt buộc)<input maxLength={200} value={block.reason} onChange={e => setBlock({ ...block, reason: e.target.value })} /></label>
      </div>
      <button disabled={busy || !block.plate.trim()}>Chặn biển này</button>
      <ul className="history">{blocks.map(b => <li key={b.plate}><div><strong>{b.plate}</strong><small>{b.reason || "Không ghi lý do"}</small></div>
        <button type="button" className="link" disabled={busy} onClick={() => removeBlock(b.plate)}>Gỡ chặn</button></li>)}</ul>
      {!blocks.length && <small>Chưa chặn biển nào.</small>}
    </form>
    </details>
  </section>;
}
