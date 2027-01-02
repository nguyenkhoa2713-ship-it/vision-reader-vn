import { type FormEvent, useEffect, useState } from "react";
import { request } from "./api.ts";

type Key = { id: number; name: string; prefix: string };

// Gọi API, giữ trạng thái bận và lỗi chung cho một khối
function useRun() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try { await work(); } catch (e) { setError((e as Error).message); }
    setBusy(false);
  }
  return { busy, error, run };
}

// Khóa bí mật chỉ hiện một lần, kèm nút sao chép
function Secret({ label, value }: { label: string; value: string }) {
  const [message, setMessage] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setMessage("Đã sao chép.");
    } catch {
      setMessage("Trình duyệt không cho sao chép, hãy bôi đen rồi chép tay.");
    }
  }
  return (
    <div className="secret">
      <span>{label}</span>
      <code>{value}</code>
      <button type="button" className="secondary" onClick={copy}>Sao chép</button>
      <small role="status">{message}</small>
    </div>
  );
}

function ApiKeys() {
  const [keys, setKeys] = useState<Key[]>();
  const [name, setName] = useState("");
  const [fresh, setFresh] = useState("");
  const [asking, setAsking] = useState(0);
  const { busy, error, run } = useRun();
  const load = async () => setKeys(await request<Key[]>("/api-keys"));
  useEffect(() => { run(load); }, []);

  function create(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const made = await request<{ key: string }>("/api-keys", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
      setFresh(made.key);
      setName("");
      await load();
    });
  }

  const revoke = (id: number) => run(async () => {
    await request(`/api-keys/${id}`, { method: "DELETE" });
    setAsking(0);
    setFresh("");
    await load();
  });

  return (
    <section aria-labelledby="key-title">
      <h2 id="key-title">API Key</h2>
      <small>Khóa cho hệ thống khác gửi tệp và lấy kết quả. Đổi mật khẩu sẽ thu hồi mọi khóa.</small>
      <form className="upload" onSubmit={create}>
        <label>Tên khóa<input value={name} maxLength={50} placeholder="Ví dụ: web kho" onChange={(e) => setName(e.target.value)} /></label>
        <button disabled={busy || !name.trim()}>Tạo khóa</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {fresh && <Secret key={fresh} label="Chép ngay, khóa chỉ hiện một lần:" value={fresh} />}
      {keys?.length === 0 && <p>Chưa có khóa nào.</p>}
      {!keys && (error
        ? <button className="secondary" disabled={busy} onClick={() => run(load)}>Thử lại</button>
        : <p>Đang tải…</p>)}
      <ul className="history">
        {keys?.map((key) => (
          <li key={key.id}>
            <div><strong>{key.name}</strong><small>{key.prefix}…</small></div>
            <div className="actions">
              {asking === key.id ? (
                <>
                  <button className="danger" disabled={busy} onClick={() => revoke(key.id)}>Thu hồi hẳn</button>
                  <button className="link" onClick={() => setAsking(0)}>Giữ lại</button>
                </>
              ) : <button className="link" disabled={busy} onClick={() => setAsking(key.id)}>Thu hồi</button>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Webhook() {
  const [saved, setSaved] = useState<string | null>(); // undefined: chưa tải được
  const [url, setUrl] = useState("");
  const [secret, setSecret] = useState("");
  const [asking, setAsking] = useState(false);
  const { busy, error, run } = useRun();
  const load = async () => setSaved((await request<{ url: string | null }>("/webhook")).url);
  useEffect(() => { run(load); }, []);

  function save(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const made = await request<{ url: string; secret: string }>("/webhook", { method: "PUT", body: JSON.stringify({ url: url.trim() }) });
      setSaved(made.url);
      setSecret(made.secret);
      setUrl("");
      setAsking(false);
    });
  }

  const remove = () => run(async () => {
    await request("/webhook", { method: "DELETE" });
    setSaved(null);
    setSecret("");
    setAsking(false);
  });

  return (
    <section aria-labelledby="hook-title">
      <h2 id="hook-title">Webhook</h2>
      <small>Khi đọc xong hoặc lỗi, máy chủ gửi mã công việc và trạng thái tới địa chỉ này.</small>
      {saved !== undefined
        ? <p className="address">{saved ? `Đang dùng: ${saved}` : "Chưa đăng ký."}</p>
        : error ? <button className="secondary" disabled={busy} onClick={() => run(load)}>Thử lại</button> : <p>Đang tải…</p>}
      <form className="upload" onSubmit={save}>
        <label>Địa chỉ https công khai<input type="url" value={url} maxLength={500} placeholder="https://…" onChange={(e) => setUrl(e.target.value)} /></label>
        {saved && <small>Lưu địa chỉ mới sẽ thay địa chỉ cũ và đổi mã bí mật.</small>}
        <button disabled={busy || !url.trim()}>Lưu webhook</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {secret && <Secret key={secret} label="Mã bí mật để kiểm tra chữ ký X-Signature, chỉ hiện một lần:" value={secret} />}
      {saved && (
        <div className="actions">
          {asking ? (
            <>
              <button className="danger" disabled={busy} onClick={remove}>Xóa hẳn</button>
              <button className="link" onClick={() => setAsking(false)}>Giữ lại</button>
            </>
          ) : <button className="link" disabled={busy} onClick={() => setAsking(true)}>Xóa webhook</button>}
        </div>
      )}
    </section>
  );
}

export function Developer() {
  return <><ApiKeys /><Webhook /></>;
}
