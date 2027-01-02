import { type FormEvent, useEffect, useState } from "react";
import { download, request } from "./api.ts";
import { Ask } from "./Ask.tsx";
import { Batch, MAX_FILES } from "./Batch.tsx";
import { DrawPad } from "./DrawPad.tsx";
import { Marks } from "./Marks.tsx";
import { Speak } from "./Speak.tsx";
import { Table } from "./Table.tsx";

type Result = { id: number; page: number; content: string; corrected_content: string | null;
  time_seconds?: number | null; bbox: number[] | null; confidence: number | null; low_confidence: boolean };
export type Job = { id: number; type: string; status: string; error_message: string | null;
  note: string | null; results: Result[] };

export const TYPES = { ocr: "Chữ in", ocr_en: "Chữ in (tiếng Anh, không dấu)", hand: "Chữ viết tay (thử nghiệm)", digit: "Chữ số viết tay", plate: "Biển số xe" };
const isOcr = (type: string) => type === "ocr" || type === "ocr_en";
const isText = (type: string) => isOcr(type) || type === "hand";
const running = (job: Job) => job.status === "pending" || job.status === "processing";

// initial và source: mở lại một mục trong lịch sử, khi đó không hiện phần tải lên
export function Workspace({ initial, source }: { initial?: Job; source?: Blob }) {
  const [type, setType] = useState("ocr");
  const [file, setFile] = useState<Blob | null>(source ?? null);
  const [many, setMany] = useState<File[]>([]); // chọn từ 2 tệp trở lên
  const [batch, setBatch] = useState<{ id: number; type: string; files: File[] }>();
  const [batchBusy, setBatchBusy] = useState(false);
  const [preview, setPreview] = useState("");
  const [size, setSize] = useState<[number, number]>();
  const [job, setJob] = useState<Job | null>(initial ?? null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [draw, setDraw] = useState(true); // chữ số: vẽ tay hay tải ảnh
  const drawing = !initial && type === "digit" && draw;
  const locked = busy || batchBusy || (job !== null && running(job));
  const fail = (e: Error) => setError(e.message);

  useEffect(() => {
    setSize(undefined);
    if (!file?.type.startsWith("image/")) return setPreview("");
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  // hỏi lại mỗi giây cho tới khi xử lý xong; lỗi mạng thì vẫn thử tiếp
  useEffect(() => {
    if (!job || !running(job)) return;
    let stopped = false;
    let timer: number;
    const poll = () => {
      timer = window.setTimeout(async () => {
        try {
          const next = await request<Job>(`/jobs/${job.id}`);
          if (stopped) return;
          setError("");
          setJob(next);
          if (running(next)) poll();
        } catch (e) {
          if (stopped) return;
          fail(e as Error);
          poll();
        }
      }, 1000);
    };
    poll();
    return () => { stopped = true; clearTimeout(timer); };
  }, [job?.id, job?.status]);

  async function act(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try { await work(); } catch (e) { fail(e as Error); }
    setBusy(false);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (many.length) {
      setError("");
      setBatch({ id: Date.now(), type, files: many });
      return;
    }
    if (!file) return;
    act(async () => {
      setJob(null);
      const body = new FormData();
      body.append("file", file);
      const { id } = await request<{ id: number }>(file.type === "video/mp4" ? "/files/video" : "/files", { method: "POST", body });
      setJob(await request<Job>("/jobs", { method: "POST", body: JSON.stringify({ file_id: id, type }) }));
    });
  }

  const post = (action: string) =>
    act(async () => setJob(await request<Job>(`/jobs/${job!.id}/${action}`, { method: "POST" })));

  return (
    <>
      {!initial && <h1>Nhận dạng ảnh</h1>}
      {!initial && <form className="upload" onSubmit={submit}>
        <fieldset disabled={locked}>
          <legend>Loại nội dung</legend>
          {Object.entries(TYPES).filter(([value]) => value !== "ocr_en").map(([value, label]) => (
            <label key={value} className="choice">
              <input type="radio" name="type" checked={type === value || (value === "ocr" && isOcr(type))}
                onChange={() => { setType(value); setFile(null); setMany([]); setBatch(undefined); setJob(null); }} />
              {label}
            </label>
          ))}
        </fieldset>
        {isOcr(type) && (
          <label>
            Ngôn ngữ
            <select value={type} disabled={locked} onChange={(e) => { setType(e.target.value); setBatch(undefined); setJob(null); }}>
              <option value="ocr">Tiếng Việt</option>
              <option value="ocr_en">Tiếng Anh, không dấu</option>
            </select>
          </label>
        )}
        {type === "digit" && (
          <fieldset disabled={locked}>
            <legend>Cách nhập</legend>
            {[true, false].map((value) => (
              <label key={String(value)} className="choice">
                <input type="radio" name="input" checked={draw === value}
                  onChange={() => { setDraw(value); setFile(null); setMany([]); setBatch(undefined); setJob(null); setError(""); }} />
                {value ? "Vẽ tay" : "Tải ảnh"}
              </label>
            ))}
          </fieldset>
        )}
        {drawing ? (
          <DrawPad disabled={locked} onChange={(next) => { setFile(next); setJob(null); setError(""); }} />
        ) : (
          <label>
            {isOcr(type) ? "Ảnh JPG, PNG hoặc tệp PDF" : type === "plate" ? "Ảnh JPG, PNG hoặc video MP4" : "Ảnh JPG hoặc PNG"} (tối đa {MAX_FILES} tệp{type === "plate" && ", video chọn từng tệp"})
            <input key={isOcr(type) ? "ocr" : type} type="file" required multiple disabled={locked}
              accept={isOcr(type) ? "image/jpeg,image/png,application/pdf" : type === "plate" ? "image/jpeg,image/png,video/mp4" : "image/jpeg,image/png"}
              onChange={(e) => {
                const files = Array.from(e.target.files ?? []);
                const tooMany = files.length > MAX_FILES;
                const mixed = files.length > 1 && files.some((f) => f.type === "video/mp4");
                setFile(files.length === 1 ? files[0] : null);
                setMany(files.length > 1 && !tooMany && !mixed ? files : []);
                setError(tooMany ? `Chỉ chọn tối đa ${MAX_FILES} tệp mỗi lần.` : mixed ? "Mỗi lần chỉ chọn một video, không chọn kèm tệp khác." : "");
                setBatch(undefined);
                setJob(null);
              }} />
          </label>
        )}
        <button disabled={locked || (!file && !many.length)}>
          {busy && !job ? "Đang tải lên…" : many.length ? `Nhận dạng ${many.length} tệp` : "Nhận dạng"}
        </button>
      </form>}

      {error && <p className="error" role="alert">{error}</p>}

      {batch && <Batch key={batch.id} type={batch.type} files={batch.files} onBusy={setBatchBusy} />}

      {preview && !drawing && (
        <div className={job && running(job) ? "preview scanning" : "preview"}>
          <img src={preview} alt="Ảnh đã chọn"
            onLoad={(e) => setSize([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])} />
          {size && (
            <svg viewBox={`0 0 ${size[0]} ${size[1]}`} aria-hidden="true">
              {job?.results.map((r) => r.bbox && (
                <rect key={r.id} x={r.bbox[0]} y={r.bbox[1]} width={r.bbox[2]} height={r.bbox[3]} />
              ))}
            </svg>
          )}
        </div>
      )}

      <section aria-live="polite">
        {job && running(job) && (
          <p>Đang xử lý… <button className="link" disabled={busy} onClick={() => post("cancel")}>Hủy</button></p>
        )}
        {job && (job.status === "failed" || job.status === "cancelled") && (
          <>
            <p className="error">{job.error_message ?? (job.status === "cancelled" ? "Đã hủy." : "Xử lý thất bại.")}</p>
            <button disabled={busy} onClick={() => post("retry")}>Chạy lại</button>
          </>
        )}
        {job?.note && <p>{job.note}</p>}
        {job?.status === "done" && job.results.length > 0 && <Results key={job.id} job={job} />}
        {job?.status === "done" && job.results.length > 0 && isText(job.type) && <Ask key={`ask-${job.id}`} jobId={job.id} />}
        {job?.status === "done" && isText(job.type) && <Table key={`table-${job.id}`} jobId={job.id} />}
        {job?.status === "done" && isText(job.type) && <Marks key={`marks-${job.id}`} jobId={job.id} />}
      </section>
    </>
  );
}

function Results({ job }: { job: Job }) {
  const initial = Object.fromEntries(job.results.map((r) => [r.id, r.corrected_content ?? r.content]));
  const [saved, setSaved] = useState<Record<number, string>>(initial);
  const [text, setText] = useState(saved);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const changed = job.results.filter((r) => text[r.id] !== saved[r.id]);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setMessage("");
    try { await work(); } catch (e) { setMessage((e as Error).message); }
    setBusy(false);
  }

  const save = () => run(async () => {
    for (const { id } of changed) {
      const content = text[id];
      await request(`/results/${id}/corrections`, { method: "POST", body: JSON.stringify({ content }) });
      setSaved((old) => ({ ...old, [id]: content }));
    }
    setMessage("Đã lưu bản sửa.");
  });

  return (
    <>
      <h2>Kết quả</h2>
      {job.results.map((r, i) => (
        <label key={r.id}>
          {isText(job.type) ? `Trang ${r.page}` : `Kết quả ${i + 1}`}
          {r.time_seconds != null && ` (giây ${r.time_seconds})`}
          <textarea rows={isText(job.type) ? 8 : 1} value={text[r.id]} disabled={busy}
            onChange={(e) => setText({ ...text, [r.id]: e.target.value })} />
          <small className={r.low_confidence ? "error" : ""}>
            {r.confidence === null ? "Chưa đánh giá được độ tin cậy"
              : `Độ tin cậy ${Math.round(r.confidence * 100)}%${r.low_confidence ? ", nên kiểm tra lại" : ""}`}
          </small>
        </label>
      ))}
      <div className="actions">
        {isText(job.type) && <Speak text={job.results.map((r) => text[r.id]).join("\n")} />}
        <button onClick={save} disabled={busy || !changed.length || changed.some((r) => !text[r.id])}>Lưu bản sửa</button>
        {["txt", "docx", "csv", "xlsx", "pdf"].map((format) => (
          <button key={format} className="link" disabled={busy || changed.length > 0}
            onClick={() => run(() => download(`/jobs/${job.id}/export?format=${format}`, `ket-qua-${job.id}.${format}`))}>
            Tải {format.toUpperCase()}
          </button>
        ))}
      </div>
      {changed.length > 0 && <small>Lưu bản sửa trước khi tải tệp.</small>}
      <p role="status">{message}</p>
    </>
  );
}
