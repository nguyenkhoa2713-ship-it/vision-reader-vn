import { useEffect, useState } from "react";
import { logout, restore, SESSION_KEY, type User } from "./api.ts";
import { AuthScreen } from "./AuthScreen.tsx";
import { History } from "./History.tsx";
import { Workspace } from "./Workspace.tsx";

export function App() {
  const [user, setUser] = useState<User | null>();
  const [error, setError] = useState("");
  const [view, setView] = useState(location.hash);

  useEffect(() => {
    const change = () => setView(location.hash);
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);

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
    const end = () => setUser(null);
    window.addEventListener("storage", sync);
    window.addEventListener("session-end", end);
    return () => {
      window.removeEventListener("storage", sync);
      window.removeEventListener("session-end", end);
    };
  }, []);

  if (error) return <main className="center"><p role="alert">{error}</p><button onClick={load}>Thử lại</button></main>;
  if (user === undefined) return <main className="center">Đang tải…</main>;
  if (!user) return <AuthScreen onDone={setUser} />;

  return (
    <>
      <header>
        <strong>Vision Reader</strong>
        <nav>
          <a href="#" aria-current={view !== "#lich-su" ? "page" : undefined}>Nhận dạng</a>
          <a href="#lich-su" aria-current={view === "#lich-su" ? "page" : undefined}>Lịch sử</a>
        </nav>
        <span>{user.email}</span>
        <button className="link" onClick={() => logout().catch(() => {}).finally(() => setUser(null))}>
          Đăng xuất
        </button>
      </header>
      <main className="page">
        {view === "#lich-su" ? <History /> : <Workspace />}
      </main>
    </>
  );
}
