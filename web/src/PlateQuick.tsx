import { useEffect, useState, type FormEvent } from "react";
import { request } from "./api.ts";

type PlateItem = { plate: string; raw_text: string; valid_format: boolean; confidence: number | null;
  bbox: number[] | null; time_seconds: number | null; crop_base64: string | null };
type Recognition = { model: string; count: number; items: PlateItem[] };
type Validation = { input: string; normalized: string | null; valid_format: boolean; province_code: string | null; message: string };

export function PlateQuick() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [imageSize, setImageSize] = useState<[number, number]>();
  const [data, setData] = useState<Recognition>();
  const [plate, setPlate] = useState("");
  const [validation, setValidation] = useState<Validation>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!file) { setPreview(""); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  async function recognize(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true); setError(""); setData(undefined);
    try {
      const body = new FormData(); body.append("file", file);
      setData(await request<Recognition>("/plate/recognize?include_crop=true", { method: "POST", body }));
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  async function validate(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try { setValidation(await request<Validation>("/plate/validate", { method: "POST", body: JSON.stringify({ plate }) })); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  return <section>
    <h1>Nhận dạng biển số nhanh</h1>
    <form className="upload" onSubmit={recognize}>
      <label>Chọn ảnh JPG hoặc PNG
        <input type="file" accept="image/jpeg,image/png" required onChange={e => { setFile(e.target.files?.[0] ?? null); setData(undefined); }} />
      </label>
      <button disabled={!file || busy}>{busy ? "Đang nhận dạng…" : "Nhận dạng biển số"}</button>
    </form>
    {preview && <div className="preview">
      <img src={preview} alt="Ảnh biển số" onLoad={e => setImageSize([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])} />
      {imageSize && <svg viewBox={`0 0 ${imageSize[0]} ${imageSize[1]}`} aria-hidden="true">
        {data?.items.map((item, i) => item.bbox && <rect key={i} x={item.bbox[0]} y={item.bbox[1]} width={item.bbox[2]} height={item.bbox[3]} />)}
      </svg>}
    </div>}
    {data && <div className="upload">
      <h2>Kết quả ({data.count})</h2><small>Mô hình: {data.model}</small>
      {!data.items.length && <p>Không phát hiện được biển số trong ảnh.</p>}
      {data.items.map((item, i) => <div className="plate-result" key={`${item.plate}-${i}`}>
        <strong>{item.plate || "Không đọc được"}</strong>
        <span>{item.valid_format ? "Định dạng hợp lệ" : "Cần kiểm tra thủ công"}</span>
        <small>{item.confidence == null ? "Không có độ tin cậy" : `Độ tin cậy: ${Math.round(item.confidence * 100)}%`}</small>
        {item.crop_base64 && <img className="crop" src={item.crop_base64} alt={`Biển số cắt ${i + 1}`} />}
      </div>)}
    </div>}
    <form className="upload" onSubmit={validate}>
      <h2>Kiểm tra định dạng biển số</h2>
      <label>Biển số<input value={plate} onChange={e => setPlate(e.target.value)} placeholder="Ví dụ: 30A12345" required /></label>
      <button className="secondary" disabled={busy || !plate.trim()}>Kiểm tra</button>
      {validation && <p role="status" className={validation.valid_format ? "success" : "error"}>{validation.message}{validation.normalized ? `: ${validation.normalized}` : ""}</p>}
    </form>
    {error && <p role="alert" className="error">{error}</p>}
  </section>;
}
