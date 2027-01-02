import { useEffect, useState } from "react";
import { fetchBlob, request } from "./api.ts";

type AdminUser = { id: number; email: string; role: string; status: string };
type Correction = { id: number; result_id: number; original: string; content: string; review_status: string; created_at: string };

const GROUPS: Record<string, string> = { users: "Người dùng", jobs_by_status: "Công việc theo trạng thái",
  jobs_by_type: "Công việc theo loại", corrections: "Bản sửa" };
const NAMES: Record<string, string> = { pending: "Đang chờ", processing: "Đang xử lý", done: "Xong", failed: "Lỗi",
  cancelled: "Đã hủy", approved: "Đã duyệt", rejected: "Từ chối", ocr: "Chữ in", ocr_en: "Chữ in tiếng Anh",
  hand: "Chữ viết tay", digit: "Chữ số", plate: "Biển số" };

export function Admin() {
  const [tab, setTab] = useState<"users" | "corrections" | "stats" | "errors">("users");
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [corrections, setCorrections] = useState<Correction[]>([]);
  const [stats, setStats] = useState<Record<string, unknown>>();
  const [errors, setErrors] = useState<Array<Record<string, unknown>>>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  async function load() {
    setError("");
    try {
      if (tab === "users") setUsers((await request<{ items: AdminUser[] }>("/admin/users")).items);
      if (tab === "corrections") setCorrections((await request<{ items: Correction[] }>("/admin/corrections?status=pending")).items);
      if (tab === "stats") setStats(await request<Record<string, unknown>>("/admin/stats"));
      if (tab === "errors") setErrors(await request<Array<Record<string, unknown>>>("/admin/errors"));
    } catch (e) { setError((e as Error).message); }
    setLoading(false);
  }
  useEffect(() => { load(); }, [tab]);
  const [image, setImage] = useState<{ id: number; url: string; type: string }>();
  useEffect(() => () => { if (image) URL.revokeObjectURL(image.url); }, [image]);
  async function showFile(id: number) {
    setError("");
    try {
      const blob = await fetchBlob(`/admin/corrections/${id}/file`);
      setImage({ id, url: URL.createObjectURL(blob), type: blob.type });
    } catch (e) { setError((e as Error).message); }
  }
  async function updateUser(id: number, patch: Partial<AdminUser>) {
    try { await request(`/admin/users/${id}`, { method: "PATCH", body: JSON.stringify(patch) }); setMessage("Đã cập nhật tài khoản."); await load(); }
    catch (e) { setError((e as Error).message); }
  }
  async function review(id: number, status: "approved" | "rejected") {
    try { await request(`/admin/corrections/${id}/review`, { method: "POST", body: JSON.stringify({ status }) }); setMessage("Đã xử lý bản sửa."); await load(); }
    catch (e) { setError((e as Error).message); }
  }
  return <section>
    <h1>Quản trị hệ thống</h1>
    <div className="actions">{(["users", "corrections", "stats", "errors"] as const).map(x => <button className={tab === x ? "" : "link"} key={x} onClick={() => { if (x !== tab) { setLoading(true); setTab(x); } setMessage(""); }}>
      {{ users: "Tài khoản", corrections: "Duyệt bản sửa", stats: "Thống kê", errors: "Lỗi xử lý" }[x]}
    </button>)}</div>
    {message && <p role="status">{message}</p>}{error && <p role="alert" className="error">{error}</p>}
    {error && <button className="secondary" onClick={() => { setLoading(true); load(); }}>Thử lại</button>}
    {loading && <div className="skeleton" role="status" aria-label="Đang tải" />}
    {!loading && !error && tab === "users" && !users.length && <p>Chưa có tài khoản nào.</p>}
    {tab === "users" && <ul className="history">{users.map(u => <li key={u.id}><div><strong>{u.email}</strong><small>{u.role} · {u.status}</small></div>
      <div className="actions"><button className="link" onClick={() => updateUser(u.id, { role: u.role === "admin" ? "user" : "admin" })}>{u.role === "admin" ? "Hạ quyền" : "Cấp admin"}</button>
        <button className="link" onClick={() => updateUser(u.id, { status: u.status === "active" ? "locked" : "active" })}>{u.status === "active" ? "Khóa" : "Mở khóa"}</button></div></li>)}</ul>}
    {tab === "corrections" && <ul className="history">{corrections.map(c => <li key={c.id}><div><strong>Bản sửa #{c.id} · Kết quả #{c.result_id}</strong>
      <small>Bản gốc: {c.original}</small><small>Bản đề xuất: {c.content}</small></div><div className="actions">
        <button className="link" onClick={() => image?.id === c.id ? setImage(undefined) : showFile(c.id)}>{image?.id === c.id ? "Ẩn tệp gốc" : "Xem tệp gốc"}</button>
        <button onClick={() => review(c.id, "approved")}>Duyệt</button><button className="danger" onClick={() => review(c.id, "rejected")}>Từ chối</button></div>
      {image?.id === c.id && (image.type.startsWith("image/") ? <img className="source" src={image.url} alt={`Ảnh gốc của bản sửa ${c.id}`} />
        : image.type.startsWith("video/") ? <video className="source" src={image.url} controls />
        : <a href={image.url} download={`ban-sua-${c.id}.pdf`}>Tải tệp PDF gốc</a>)}
    </li>)}</ul>}
    {!loading && !error && tab === "corrections" && !corrections.length && <p>Không có bản sửa nào đang chờ duyệt.</p>}
    {tab === "stats" && stats && Object.entries(stats).map(([group, value]) => <div key={group} className="stat-group">
      <h2>{GROUPS[group] ?? group}</h2>
      <div className="metric-grid">{Object.entries(typeof value === "object" && value ? value : { "Tổng số": value }).map(([key, n]) =>
        <div key={key}><small>{NAMES[key] ?? key}</small><strong>{String(n)}</strong></div>)}</div>
    </div>)}
    {tab === "errors" && <ul className="history">{errors.map(e => <li key={String(e.job_id)}><div><strong>Công việc #{String(e.job_id)} · {NAMES[String(e.type)] ?? String(e.type)}</strong>
      <small>Mã lỗi: {String(e.error_code)} · Người dùng #{String(e.user_id)} · {new Date(String(e.updated_at)).toLocaleString("vi-VN")}</small></div></li>)}</ul>}
    {!loading && !error && tab === "errors" && !errors.length && <p>Không có công việc nào bị lỗi.</p>}
  </section>;
}
