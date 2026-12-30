import { useEffect, useState } from "react";
import { request } from "./api.ts";
import { type Job, Workspace } from "./Workspace.tsx";

export const MAX_FILES = 30;

type Item = { file: File; job?: Job; error?: string };

const running = (job?: Job) => job?.status === "pending" || job?.status === "processing";
const STATUS: Record<string, string> = {
  pending: "Đang chờ", processing: "Đang xử lý", done: "Xong", failed: "Lỗi", cancelled: "Đã hủy",
};

export function Batch({ type, files, onBusy }: { type: string; files: File[]; onBusy: (busy: boolean) => void }) {
  const [items, setItems] = useState<Item[]>(files.map((file) => ({ file })));
  const [open, setOpen] = useState<number>();
  const [message, setMessage] = useState("");

  // Gửi lần lượt từng tệp rồi hỏi trạng thái cho tới khi xong hết.
  useEffect(() => {
    let stopped = false;
    const list: Item[] = files.map((file) => ({ file }));
    const show = () => !stopped && setItems(list.map((item) => ({ ...item })));

    async function start() {
      onBusy(true);
      for (const item of list) {
        if (stopped) return;
        try {
          const body = new FormData();
          body.append("file", item.file);
          const { id } = await request<{ id: number }>("/files", { method: "POST", body });
          item.job = await request<Job>("/jobs", { method: "POST", body: JSON.stringify({ file_id: id, type }) });
        } catch (e) {
          item.error = (e as Error).message; // một tệp lỗi không làm dừng các tệp còn lại
        }
        show();
      }
      while (!stopped && list.some((item) => running(item.job))) {
        await new Promise((done) => setTimeout(done, 2000));
        for (const item of list) {
          if (stopped) return;
          if (!running(item.job)) continue;
          try {
            item.job = await request<Job>(`/jobs/${item.job!.id}`);
            show();
          } catch (e) {
            setMessage((e as Error).message); // mất mạng thì vòng sau thử lại
          }
        }
      }
      if (!stopped) onBusy(false);
    }

    // hoãn một nhịp để StrictMode (chạy effect hai lần khi phát triển) không gửi trùng
    const timer = window.setTimeout(start, 0);
    return () => {
      stopped = true;
      clearTimeout(timer);
      onBusy(false);
    };
  }, []);

  const finished = items.filter((item) => item.error || (item.job && !running(item.job))).length;

  async function downloadAll() {
    setMessage("");
    try {
      const parts: string[] = [];
      for (const item of items) {
        let text = item.error ?? "Không đọc được";
        if (item.job) {
          const job = await request<Job>(`/jobs/${item.job.id}`); // lấy cả bản sửa vừa lưu
          if (job.status === "done") {
            text = job.results.map((r) => r.corrected_content ?? r.content).join("\n") || (job.note ?? "");
          }
        }
        parts.push(`===== ${item.file.name} =====\n${text}`);
      }
      const link = document.createElement("a");
      // BOM để Notepad hiện đúng dấu tiếng Việt
      link.href = URL.createObjectURL(new Blob(["\ufeff" + parts.join("\n\n")], { type: "text/plain" }));
      link.download = "ket-qua.txt";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    } catch (e) {
      setMessage((e as Error).message);
    }
  }

  return (
    <section>
      <p role="status">Đã xử lý {finished}/{items.length} tệp. Giữ nguyên trang này cho tới khi xong.</p>
      {finished === items.length && <button onClick={downloadAll}>Tải tất cả (TXT)</button>}
      {message && finished < items.length && <p className="error">{message}</p>}
      {items.map((item, i) => (
        <div key={i}>
          <button type="button" className="link" disabled={!item.job || running(item.job)}
            aria-expanded={open === i} onClick={() => setOpen(open === i ? undefined : i)}>
            {i + 1}. {item.file.name}
          </button>
          <small className={item.error || item.job?.status === "failed" ? "error" : ""}>
            {" "}{item.error ?? (item.job ? STATUS[item.job.status] : "Chờ tải lên")}
            {item.job?.status === "done" && `: ${item.job.results.map((r) => r.content).join(" ").slice(0, 60)}`}
            {item.job?.results.some((r) => r.low_confidence) && " (nên kiểm tra lại)"}
          </small>
          {open === i && item.job && <Workspace initial={item.job} source={item.file} />}
        </div>
      ))}
    </section>
  );
}
