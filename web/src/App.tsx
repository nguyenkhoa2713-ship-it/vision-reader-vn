import { useEffect, useState } from "react";
import { logout, restore, SESSION_KEY, type User } from "./api.ts";
import { AuthScreen } from "./AuthScreen.tsx";

export function App() {
  const [user, setUser] = useState<User | null>();
  const [error, setError] = useState("");

  function load() {
    setError("");
    restore().then(setUser, (e: Error) => setError(e.message));
  }

  useEffect(() => {
    load();
    // đăng xuất ở tab khác thì tab này cũng thoát
    const sync = (e: StorageEvent) => {
      if (e.key === SESSION_KEY && !e.newValue) setUser(null);
    };
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, []);

  if (error) return <main className="center"><p role="alert">{error}</p><button onClick={load}>Thử lại</button></main>;
  if (user === undefined) return <main className="center">Đang tải…</main>;
  if (!user) return <AuthScreen onDone={setUser} />;

  return (
    <>
      <header>
        <strong>Vision Reader</strong>
        <span>{user.email}</span>
        <button className="link" onClick={() => logout().catch(() => {}).finally(() => setUser(null))}>
          Đăng xuất
        </button>
      </header>
      <main className="page">
        <h1>Bạn đã đăng nhập</h1>
        <p>Phần tải ảnh và xem kết quả sẽ nằm ở đây.</p>
      </main>
    </>
  );
}
