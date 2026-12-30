import { type FormEvent, useState } from "react";
import { login, register, type User } from "./api.ts";

export function AuthScreen({ onDone }: { onDone: (user: User) => void }) {
  const [isNew, setNew] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [show, setShow] = useState(false);
  const action = isNew ? "Tạo tài khoản" : "Đăng nhập";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const auth = isNew ? register : login;
      onDone(await auth(String(data.get("email")), String(data.get("password"))));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <section className="intro">
        <div className="frame" aria-hidden="true">
          <span className="plate">30A-123.45</span>
          <span className="tag">Biển số xe</span>
        </div>
        <h1>Đọc chữ trong ảnh của bạn</h1>
        <p>Chữ số viết tay, văn bản tiếng Việt và biển số xe. Sửa lại kết quả rồi xuất ra tệp.</p>
      </section>
      <form onSubmit={submit}>
        <h2>{action}</h2>
        <label>Email<input name="email" type="email" autoComplete="email" required /></label>
        <div className="field">
          <label htmlFor="password">Mật khẩu</label>
          <div className="password">
            <input id="password" name="password" type={show ? "text" : "password"} minLength={8} maxLength={128} required
              autoComplete={isNew ? "new-password" : "current-password"} />
            <button type="button" className="link" aria-controls="password" onClick={() => setShow(!show)}>
              {show ? "Ẩn" : "Hiện"}
            </button>
          </div>
          {isNew && <small>Ít nhất 8 ký tự</small>}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        <button disabled={busy}>{busy ? "Đang xử lý…" : action}</button>
        <button type="button" className="link" disabled={busy}
          onClick={() => { setNew(!isNew); setError(""); }}>
          {isNew ? "Đã có tài khoản? Đăng nhập" : "Chưa có tài khoản? Đăng ký"}
        </button>
      </form>
    </main>
  );
}
