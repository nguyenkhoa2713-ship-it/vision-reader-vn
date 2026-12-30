import { useEffect, useState } from "react";
import { request } from "./api.ts";

type AdminUser = { id: number; email: string; role: string; status: string };
type Correction = { id: number; result_id: number; original: string; content: string; review_status: string; created_at: string };

export function Admin() {
  const [tab, setTab] = useState<"users" | "corrections" | "stats" | "errors">("users");
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [corrections, setCorrections] = useState<Correction[]>([]);
  const [stats, setStats] = useState<Record<string, unknown>>();
  const [errors, setErrors] = useState<Array<Record<string, unknown>>>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  async function load() {
    setError("");
    try {
      if (tab === "users") setUsers((await request<{ items: AdminUser[] }>("/admin/users")).items);
      if (tab === "corrections") setCorrections((await request<{ items: Correction[] }>("/admin/corrections?status=pending")).items);
      if (tab === "stats") setStats(await request<Record<string, unknown>>("/admin/stats"));
      if (tab === "errors") setErrors(await request<Array<Record<string, unknown>>>("/admin/errors"));
    } catch (e) { setError((e as Error).message); }
  }
  useEffect(() => { load(); }, [tab]);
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
    <div className="actions">{(["users", "corrections", "stats", "errors"] as const).map(x => <button className={tab === x ? "" : "link"} key={x} onClick={() => { setTab(x); setMessage(""); }}>
      {{ users: "Tài khoản", corrections: "Duyệt bản sửa", stats: "Thống kê", errors: "Lỗi xử lý" }[x]}
    </button>)}</div>
    {message && <p role="status">{message}</p>}{error && <p role="alert" className="error">{error}</p>}
    {tab === "users" && <ul className="history">{users.map(u => <li key={u.id}><div><strong>{u.email}</strong><small>{u.role} · {u.status}</small></div>
      <div className="actions"><button className="link" onClick={() => updateUser(u.id, { role: u.role === "admin" ? "user" : "admin" })}>{u.role === "admin" ? "Hạ quyền" : "Cấp admin"}</button>
        <button className="link" onClick={() => updateUser(u.id, { status: u.status === "active" ? "locked" : "active" })}>{u.status === "active" ? "Khóa" : "Mở khóa"}</button></div></li>)}</ul>}
    {tab === "corrections" && <ul className="history">{corrections.map(c => <li key={c.id}><div><strong>Bản sửa #{c.id} · Kết quả #{c.result_id}</strong>
      <small>Bản gốc: {c.original}</small><small>Bản đề xuất: {c.content}</small></div><div className="actions">
        <button onClick={() => review(c.id, "approved")}>Duyệt</button><button className="danger" onClick={() => review(c.id, "rejected")}>Từ chối</button></div></li>)}</ul>}
    {tab === "stats" && <pre className="json-result">{JSON.stringify(stats ?? {}, null, 2)}</pre>}
    {tab === "errors" && <pre className="json-result">{JSON.stringify(errors, null, 2)}</pre>}
  </section>;
}
