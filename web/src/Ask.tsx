import { type FormEvent, useEffect, useRef, useState } from "react";
import { ApiError, request } from "./api.ts";

type Reply = { answer?: string; quote?: string; translation?: string; truncated: boolean; parts?: number };
type Task = { path: "/ai/ask" | "/ai/translate"; body: { question?: string; target?: "en" | "vi" } };

// Hỏi đáp, tóm tắt, dịch trên chữ đã đọc (cùng API với app mobile)
export function Ask({ jobId }: { jobId: number }) {
  const [question, setQuestion] = useState("");
  const [task, setTask] = useState<Task>();
  const [done, setDone] = useState<string[]>([]);
  const [total, setTotal] = useState(0);
  const [quote, setQuote] = useState("");
  const [partial, setPartial] = useState(false); // máy chủ chỉ đọc một phần tài liệu
  const [busy, setBusy] = useState(false);
  const [waiting, setWaiting] = useState(0);
  const [error, setError] = useState("");
  const alive = useRef(true); // rời trang thì không gọi tiếp
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  // Máy chủ giới hạn số lần gọi mỗi phút (429): đợi rồi tự gọi lại
  async function call(path: string, body: object): Promise<Reply> {
    for (let tries = 0; ; tries++) {
      try {
        return await request<Reply>(path, { method: "POST", body: JSON.stringify(body) });
      } catch (e) {
        if (!(e instanceof ApiError) || e.status !== 429 || tries >= 3) throw e;
        for (let left = 60; left > 0 && alive.current; left--) {
          setWaiting(left);
          await new Promise((next) => setTimeout(next, 1000));
        }
        setWaiting(0);
        if (!alive.current) throw e;
      }
    }
  }

  // Chạy lần lượt từng phần. Lỗi giữa chừng thì giữ phần đã xong để bấm "Làm tiếp"
  async function run(next: Task, parts: string[] = []) {
    setBusy(true);
    setError("");
    setTask(next);
    setDone(parts);
    if (!parts.length) { setTotal(0); setQuote(""); setPartial(false); }
    try {
      let count = 1;
      do {
        const r = await call(next.path, { job_id: jobId, ...next.body, part: parts.length });
        if (!alive.current) return;
        count = r.parts ?? 1;
        const text = r.translation ?? r.answer ?? "";
        parts = [...parts, next.path === "/ai/ask" && count > 1 ? `Phần ${parts.length + 1}/${count}:\n${text}` : text];
        setDone(parts);
        setTotal(count);
        setQuote(count === 1 ? r.quote ?? "" : "");
        setPartial(!!next.body.question && r.truncated);
      } while (parts.length < count);
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  function ask(event: FormEvent) {
    event.preventDefault();
    if (question.trim()) run({ path: "/ai/ask", body: { question: question.trim() } });
  }

  const unfinished = !busy && done.length > 0 && done.length < total;
  return (
    <section className="ask" aria-labelledby="ask-title">
      <h2 id="ask-title">Hỏi đáp và dịch</h2>
      <small>AI dùng chữ đã lưu. Nếu vừa sửa kết quả, hãy lưu bản sửa trước.</small>
      <form onSubmit={ask}>
        <input value={question} maxLength={500} aria-label="Câu hỏi về tài liệu"
          placeholder="Ví dụ: Tổng tiền là bao nhiêu?" onChange={(e) => setQuestion(e.target.value)} />
        <button disabled={busy || !question.trim()}>Hỏi</button>
      </form>
      <div className="actions">
        <button className="secondary" disabled={busy} onClick={() => run({ path: "/ai/ask", body: {} })}>Tóm tắt</button>
        <button className="secondary" disabled={busy} onClick={() => run({ path: "/ai/translate", body: { target: "en" } })}>Dịch sang Anh</button>
        <button className="secondary" disabled={busy} onClick={() => run({ path: "/ai/translate", body: { target: "vi" } })}>Dịch sang Việt</button>
      </div>
      <div role="status">
        {busy && <p>{waiting ? `Đang chờ ${waiting} giây để gọi AI tiếp…` : "Đang suy nghĩ, lần đầu có thể lâu…"}
          {total > 1 && ` (đã xong ${done.length}/${total} phần)`}</p>}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {unfinished && task && <button onClick={() => run(task, done)}>Làm tiếp</button>}
      {done.length > 0 && (
        <>
          <p className="answer">{done.join(task?.path === "/ai/translate" ? "\n" : "\n\n")}</p>
          {quote && <blockquote>Căn cứ: “{quote}”</blockquote>}
          {partial && <small>Tài liệu dài, AI chỉ đọc các đoạn liên quan.</small>}
          <small>AI có thể trả lời sai, hãy so lại với giấy tờ.</small>
        </>
      )}
    </section>
  );
}
