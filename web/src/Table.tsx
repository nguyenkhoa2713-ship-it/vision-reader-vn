import { useState } from "react";
import { request } from "./api.ts";

type Data = { tables: { page: number; rows: string[][] }[]; truncated: boolean };

// Dán thẳng vào Excel được; ô bắt đầu bằng = hoặc @ thêm dấu ' để không chạy thành công thức
const toText = (rows: string[][]) =>
  rows.map((row) => row.map((cell) => (/^[=@]/.test(cell) ? `'${cell}` : cell)).join("\t")).join("\n");

// Đọc bảng có kẻ khung từ tệp gốc (cùng API với app mobile)
export function Table({ jobId }: { jobId: number }) {
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function read() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      setData(await request<Data>(`/ocr/table/${jobId}`, { method: "POST" }));
    } catch (e) {
      setError((e as Error).message);
    }
    setBusy(false);
  }

  async function copy(rows: string[][], number: number) {
    try {
      await navigator.clipboard.writeText(toText(rows));
      setMessage(`Đã sao chép bảng ${number}.`);
    } catch {
      setMessage("Trình duyệt không cho sao chép, hãy bôi đen bảng rồi chép tay.");
    }
  }

  return (
    <section className="tables" aria-labelledby="table-title">
      <h2 id="table-title">Đọc bảng</h2>
      <small>Chỉ đọc được bảng có kẻ khung.</small>
      <div className="actions">
        <button className="secondary" disabled={busy} onClick={read}>{busy ? "Đang đọc bảng…" : "Đọc bảng"}</button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {data?.tables.map((table, n) => (
        <div key={n}>
          <div className="table-scroll" tabIndex={0} role="region" aria-label={`Bảng ${n + 1}`}>
            <table>
              <caption>Bảng {n + 1} (trang {table.page})</caption>
              <tbody>
                {table.rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
          <button className="link" onClick={() => copy(table.rows, n + 1)}>Sao chép bảng {n + 1}</button>
        </div>
      ))}
      <p role="status">{message}</p>
      {data?.truncated && <small>Tài liệu quá lớn, mới đọc một phần.</small>}
      {data && <small>Chữ và số trong bảng có thể đọc sai, hãy so lại với giấy.</small>}
    </section>
  );
}
