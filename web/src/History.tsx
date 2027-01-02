import { type FormEvent, useEffect, useState } from "react";
import { fetchBlob, request } from "./api.ts";
import { type Job, TYPES, Workspace } from "./Workspace.tsx";

type Item = { id: number; file_id: number; file_name: string; type: keyof typeof TYPES;
  status: string; preview: string; created_at: string };
type Page = { items: Item[]; total: number; page_size: number };

const STATUS: Record<string, string> = { pending: "Đang chờ", processing: "Đang xử lý", done: "Xong",
  failed: "Lỗi", cancelled: "Đã hủy" };

export function History() {
  const [filter, setFilter] = useState<Record<string, string>>({});
  const [page, setPage] = useState(1);
  const [version, setVersion] = useState(0);
  const [data, setData] = useState<Page>();
  const [error, setError] = useState("");
  const [opened, setOpened] = useState<{ job: Job; source?: Blob }>();
  const [deleting, setDeleting] = useState<number>();
  const [more, setMore] = useState(false); // điện thoại: mở bộ lọc phụ
  const fail = (e: Error) => setError(e.message);

  useEffect(() => {
    let stale = false; // bỏ phản hồi cũ nếu người dùng đã đổi bộ lọc
    setData(undefined);
    setError("");
    const query = new URLSearchParams({ ...filter, page: String(page) });
    request<Page>(`/results?${query}`).then(
      (next) => { if (!stale) setData(next); },
      (e: Error) => { if (!stale) fail(e); });
    return () => { stale = true; };
  }, [filter, page, version]);

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const entries = [...new FormData(event.currentTarget)].filter(([, value]) => value) as [string, string][];
    const next = Object.fromEntries(entries);
    if (next.date_from && next.date_to && next.date_from > next.date_to) {
      setError("\"Từ ngày\" đang sau \"Đến ngày\". Hãy chọn lại.");
      return;
    }
    setFilter(next);
    setPage(1);
  }

  async function open(item: Item) {
    setError("");
    try {
      const job = await request<Job>(`/jobs/${item.id}`);
      // không tải được ảnh thì vẫn xem được chữ
      const source = await fetchBlob(`/files/${item.file_id}/content`).catch(() => undefined);
      setOpened({ job, source });
    } catch (e) {
      fail(e as Error);
    }
  }

  async function remove(id: number) {
    setError("");
    try {
      await request(`/results/${id}`, { method: "DELETE" });
      setDeleting(undefined);
      if (data?.items.length === 1 && page > 1) setPage(page - 1);
      else setVersion(version + 1);
    } catch (e) {
      fail(e as Error);
    }
  }

  if (opened) {
    return (
      <>
        <button className="link back" onClick={() => { setOpened(undefined); setVersion(version + 1); }}>
          Quay lại lịch sử
        </button>
        <Workspace key={opened.job.id} initial={opened.job} source={opened.source} />
      </>
    );
  }

  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  const extra = Object.keys(filter).filter((key) => key !== "q").length;
  return (
    <>
      <h1>Lịch sử</h1>
      <form key={Object.keys(filter).length ? "filtered" : "empty"} className={more ? "filters open" : "filters"} onSubmit={search}>
        <label>Tìm kiếm<input name="q" type="search" maxLength={100} placeholder="Tên tệp, nội dung" defaultValue={filter.q} /></label>
        <label>Loại
          <select name="type" defaultValue={filter.type}>
            <option value="">Tất cả</option>
            {Object.entries(TYPES).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
          </select>
        </label>
        <label>Trạng thái
          <select name="status" defaultValue={filter.status}>
            <option value="">Tất cả</option>
            {Object.entries(STATUS).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
          </select>
        </label>
        <label>Từ ngày<input name="date_from" type="date" defaultValue={filter.date_from} /></label>
        <label>Đến ngày<input name="date_to" type="date" defaultValue={filter.date_to} /></label>
        <button>Tìm</button>
        <button type="button" className="secondary more" aria-expanded={more} onClick={() => setMore(!more)}>
          {more ? "Ẩn bộ lọc" : extra ? `Bộ lọc (${extra})` : "Bộ lọc"}
        </button>
        {Object.keys(filter).length > 0 && (
          <button type="button" className="link" onClick={() => { setFilter({}); setPage(1); }}>Xóa bộ lọc</button>
        )}
      </form>

      {error && <p className="error" role="alert">{error}</p>}
      {!data && !error && <div className="skeleton" role="status" aria-label="Đang tải lịch sử" />}
      {!data && error && <button className="secondary" onClick={() => setVersion(version + 1)}>Thử lại</button>}
      {data && data.total === 0 && (
        <p>{Object.keys(filter).length ? "Không có mục nào khớp bộ lọc." : <>Chưa có gì. <a href="#">Tải ảnh đầu tiên</a></>}</p>
      )}

      <ul className="history">
        {data?.items.map((item) => (
          <li key={item.id}>
            <div>
              <strong>{item.file_name}</strong>
              <small>{TYPES[item.type]}, {STATUS[item.status]}, {new Date(item.created_at).toLocaleString("vi-VN")}</small>
              <span>{item.preview}</span>
            </div>
            <div className="actions">
              {deleting === item.id ? (
                <>
                  <button className="danger" onClick={() => remove(item.id)}>Xóa hẳn</button>
                  <button className="link" onClick={() => setDeleting(undefined)}>Giữ lại</button>
                </>
              ) : (
                <>
                  <button className="secondary" onClick={() => open(item)}>Mở</button>
                  <button className="link" onClick={() => setDeleting(item.id)}>Xóa</button>
                </>
              )}
            </div>
          </li>
        ))}
      </ul>

      {pages > 1 && (
        <div className="actions">
          <button className="link" disabled={page <= 1} onClick={() => setPage(page - 1)}>Trang trước</button>
          <span>Trang {page}/{pages}</span>
          <button className="link" disabled={page >= pages} onClick={() => setPage(page + 1)}>Trang sau</button>
        </div>
      )}
    </>
  );
}
