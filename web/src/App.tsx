import { useEffect, useState } from "react";
import { logout, restore, SESSION_KEY, type User } from "./api.ts";
import { AuthScreen } from "./AuthScreen.tsx";
import { History } from "./History.tsx";
import { Workspace } from "./Workspace.tsx";
import { PlateQuick } from "./PlateQuick.tsx";
import { Extract } from "./Extract.tsx";
import { Parking } from "./Parking.tsx";
import { Admin } from "./Admin.tsx";
import { Account } from "./Account.tsx";

const knownViews = ["#nhan-dang", "#bien-so", "#trich-xuat", "#lich-su", "#bai-xe", "#quan-tri", "#tai-khoan"];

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
  const activeView = knownViews.includes(view) ? view : "#nhan-dang";

  return (
    <>
      <header>
        <strong>Vision Reader</strong>
        <nav>
          <a href="#nhan-dang" aria-current={activeView === "#nhan-dang" ? "page" : undefined}>Nhận dạng</a>
          <a href="#bien-so" aria-current={activeView === "#bien-so" ? "page" : undefined}>Biển số</a>
          <a href="#trich-xuat" aria-current={activeView === "#trich-xuat" ? "page" : undefined}>Trích xuất</a>
          <a href="#lich-su" aria-current={activeView === "#lich-su" ? "page" : undefined}>Lịch sử</a>
          {user.role === "admin" && <>
            <a href="#bai-xe" aria-current={activeView === "#bai-xe" ? "page" : undefined}>Bãi xe</a>
            <a href="#quan-tri" aria-current={activeView === "#quan-tri" ? "page" : undefined}>Quản trị</a>
          </>}
          <a href="#tai-khoan" aria-current={activeView === "#tai-khoan" ? "page" : undefined}>Tài khoản</a>
        </nav>
        <span>{user.email}</span>
        <button className="link" onClick={() => logout().catch(() => {}).finally(() => setUser(null))}>Đăng xuất</button>
      </header>
      <main className="page">
        {activeView === "#lich-su" ? <History />
          : activeView === "#bien-so" ? <PlateQuick />
          : activeView === "#trich-xuat" ? <Extract />
          : activeView === "#bai-xe" && user.role === "admin" ? <Parking />
          : activeView === "#quan-tri" && user.role === "admin" ? <Admin />
          : activeView === "#tai-khoan" ? <Account email={user.email} />
          : <Workspace />}
      </main>
    </>
  );
}
