import { useEffect, useState, type FormEvent } from "react";
import { request } from "./api.ts";

type DocType = "invoice" | "receipt" | "vehicle_registration" | "cccd";
type Extracted = { job_id: number; result_id: number; doc_type: DocType; fields: Record<string, string | null>;
  found_fields: number; total_fields: number; needs_manual_review: boolean; method: string };
const labels: Record<DocType, string> = { invoice: "Hóa đơn", receipt: "Phiếu thu", vehicle_registration: "Đăng ký xe", cccd: "Căn cước công dân" };
const names: Record<string, string> = {
  invoice_number: "Số hóa đơn", receipt_number: "Số phiếu", issue_date: "Ngày lập", tax_code: "Mã số thuế",
  seller: "Đơn vị bán", total_amount: "Tổng tiền", vat: "Thuế GTGT", payer: "Người nộp", reason: "Lý do nộp",
  amount: "Số tiền", plate: "Biển số", owner: "Chủ xe", chassis_number: "Số khung", engine_number: "Số máy",
  brand: "Nhãn hiệu", id_number: "Số căn cước", full_name: "Họ tên", birth_date: "Ngày sinh",
  gender: "Giới tính", hometown: "Quê quán", residence: "Nơi thường trú",
};

export function Extract() {
  const [jobId, setJobId] = useState("");
  const [docType, setDocType] = useState<DocType | "auto">("auto");
  const [result, setResult] = useState<Extracted>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [jobs, setJobs] = useState<{ id: number; file_name: string }[]>();
  useEffect(() => {
    Promise.all(["ocr", "ocr_en", "hand"].map(type =>
      request<{ items: { id: number; file_name: string }[] }>(`/results?type=${type}&status=done`)))
      .then(pages => setJobs(pages.flatMap(p => p.items).sort((a, b) => b.id - a.id)),
        (e: Error) => setError(e.message));
  }, []);
  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError(""); setResult(undefined);
    try { setResult(await request<Extracted>("/ocr/extract", { method: "POST", body: JSON.stringify({ job_id: Number(jobId), doc_type: docType }) })); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  function copy() {
    if (result) navigator.clipboard.writeText(JSON.stringify(result.fields, null, 2)).catch(() => setError("Không thể sao chép JSON trên trình duyệt này."));
  }
  return <section>
    <h1>Trích xuất thông tin giấy tờ</h1>
    <p>Chọn một tệp đã nhận dạng xong, để tách thông tin. Nếu tự nhận sai, hãy chọn đúng loại giấy tờ.</p>
    {jobs && !jobs.length && <p>Chưa có tệp nào. <a href="#nhan-dang">Nhận dạng tệp đầu tiên</a></p>}
    <form className="upload" onSubmit={submit}>
      <label>Tệp đã nhận dạng
        <select value={jobId} onChange={e => { setJobId(e.target.value); setResult(undefined); }} required>
          <option value="">{jobs ? "Chọn tệp" : "Đang tải…"}</option>
          {jobs?.map(j => <option key={j.id} value={j.id}>#{j.id} · {j.file_name}</option>)}
        </select>
      </label>
      <label>Loại giấy tờ<select value={docType} onChange={e => setDocType(e.target.value as DocType | "auto")}>
        <option value="auto">Tự nhận</option>
        {Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <button disabled={busy || !jobId}>{busy ? "Đang trích xuất…" : "Trích xuất dữ liệu"}</button>
    </form>
    {error && <p role="alert" className="error">{error}</p>}
    {result && <div className="upload">
      <h2>{labels[result.doc_type]} · Công việc #{result.job_id}</h2>
      <p>{result.found_fields}/{result.total_fields} trường được tìm thấy. {result.needs_manual_review ? "Cần kiểm tra và chỉnh sửa thủ công." : "Đã tìm thấy các trường theo mẫu."}</p>
      <div className="field-grid">{Object.entries(result.fields).map(([key, value]) => <label key={key}>{names[key] ?? key.replaceAll("_", " ")}
        <input value={value ?? ""} readOnly placeholder="Không tìm thấy trong nội dung OCR" />
      </label>)}</div>
      <button type="button" className="secondary" onClick={copy}>Sao chép JSON</button>
      <details><summary>Xem JSON</summary><pre className="json-result">{JSON.stringify(result.fields, null, 2)}</pre></details>
      <small>Phương pháp: {result.method}. Kết quả regex là gợi ý, không thay thế việc xác minh giấy tờ.</small>
    </div>}
  </section>;
}
