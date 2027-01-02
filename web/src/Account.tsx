import { type FormEvent, useState } from "react";
import { clearSession, request } from "./api.ts";
import { Developer } from "./Developer.tsx";

export function Account({ email }: { email: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const [old_password, new_password, again] = ["old", "new", "again"].map((name) => String(data.get(name)));
    if (new_password !== again) return setError("Hai lần nhập mật khẩu mới chưa khớp.");
    setBusy(true);
    setError("");
    try {
      await request("/auth/change-password", { method: "POST", body: JSON.stringify({ old_password, new_password }) });
      clearSession(); // máy chủ đã đăng xuất mọi phiên
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return <section>
    <h1>Tài khoản</h1>
    <p>{email}</p>
    <form className="upload" onSubmit={submit}>
      <h2>Đổi mật khẩu</h2>
      <label>Mật khẩu hiện tại<input name="old" type="password" autoComplete="current-password" maxLength={128} required /></label>
      <label>Mật khẩu mới (ít nhất 8 ký tự)<input name="new" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
      <label>Nhập lại mật khẩu mới<input name="again" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
      <small>Đổi xong bạn sẽ bị đăng xuất trên mọi thiết bị và cần đăng nhập lại.</small>
      {error && <p className="error" role="alert">{error}</p>}
      <button disabled={busy}>{busy ? "Đang đổi…" : "Đổi mật khẩu"}</button>
    </form>
    <Developer />
  </section>;
}
