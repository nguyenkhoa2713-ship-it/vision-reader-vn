import { type FormEvent, useEffect, useState } from "react";
import { request } from "./api.ts";

type Pass = { plate: string; owner: string; start_date: string; end_date: string };

// ngày theo giờ Việt Nam, dạng YYYY-MM-DD
const day = (offset = 0) => new Date(Date.now() + 7 * 3600e3 + offset * 86400e3).toISOString().slice(0, 10);
const show = (value: string) => value.split("-").reverse().join("/");
const empty = (): Pass => ({ plate: "", owner: "", start_date: day(), end_date: day(29) });

export function Passes() {
  const [passes, setPasses] = useState<Pass[]>([]);
  const [form, setForm] = useState(empty);
  const [deleting, setDeleting] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => request<Pass[]>("/parking/passes").then(setPasses);
  useEffect(() => { load().catch((e: Error) => setError(e.message)); }, []);

  async function run(work: () => Promise<string>) {
    setBusy(true); setError(""); setMessage("");
    try { const done = await work(); await load(); setMessage(done); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    if (form.end_date < form.start_date) return setError("Ngày hết hạn đang trước ngày bắt đầu.");
    run(async () => {
      const saved = await request<Pass>("/parking/passes", { method: "PUT", body: JSON.stringify(form) });
      setForm(empty());
      return `Đã lưu vé tháng cho biển ${saved.plate}.`;
    });
  }
  const remove = (plate: string) => run(async () => {
    await request(`/parking/passes/${plate}`, { method: "DELETE" });
    setDeleting("");
    return `Đã hủy vé tháng của biển ${plate}.`;
  });
  const status = (p: Pass) => p.end_date < day() ? "Hết hạn" : p.start_date > day() ? "Chưa tới ngày" : "Còn hạn";

  return <form className="upload" onSubmit={submit}>
    <h2>Vé tháng</h2>
    <div className="field-grid">
      <label>Biển số đăng ký<input required value={form.plate} onChange={e => setForm({ ...form, plate: e.target.value.toUpperCase() })} /></label>
      <label>Chủ xe (không bắt buộc)<input maxLength={100} value={form.owner} onChange={e => setForm({ ...form, owner: e.target.value })} /></label>
      <label>Ngày bắt đầu<input type="date" required value={form.start_date} onChange={e => setForm({ ...form, start_date: e.target.value })} /></label>
      <label>Ngày hết hạn<input type="date" required min={form.start_date} value={form.end_date} onChange={e => setForm({ ...form, end_date: e.target.value })} /></label>
    </div>
    <button disabled={busy || !form.plate.trim()}>Lưu vé tháng</button>
    {message && <p role="status">{message}</p>}{error && <p role="alert" className="error">{error}</p>}
    <ul className="history">{passes.map(p => <li key={p.plate}>
      <div><strong>{p.plate}</strong><small>{p.owner || "Không ghi chủ xe"}</small>
        <small className={status(p) === "Hết hạn" ? "error" : ""}>{status(p)}: {show(p.start_date)} đến {show(p.end_date)}</small></div>
      <div className="actions">{deleting === p.plate ? <>
        <button type="button" className="danger" disabled={busy} onClick={() => remove(p.plate)}>Hủy vé</button>
        <button type="button" className="link" onClick={() => setDeleting("")}>Giữ lại</button>
      </> : <>
        <button type="button" className="link" onClick={() => setForm(p)}>Gia hạn</button>
        <button type="button" className="link" onClick={() => setDeleting(p.plate)}>Hủy</button>
      </>}</div></li>)}</ul>
    {!passes.length && <small>Chưa có vé tháng nào.</small>}
  </form>;
}
