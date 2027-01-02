import { useState } from "react";
import { request } from "./api.ts";

type Mark = { page: number; color?: string; image: string };
type Kind = "seal" | "signature";
type Found = { marks: Mark[]; truncated: boolean };

const KINDS = {
  seal: { button: "Tìm con dấu", name: "con dấu", none: "Không thấy con dấu đỏ hoặc xanh.",
    note: "Con dấu chỉ tìm theo màu và hình dạng, không xác định thật hay giả." },
  signature: { button: "Tìm chữ ký", name: "chữ ký", none: "Không thấy chữ ký.",
    note: "Chữ ký chỉ tìm vị trí, không xác minh của ai hay thật giả." },
};

// Tìm con dấu, chữ ký trên tệp gốc (cùng API với app mobile)
export function Marks({ jobId }: { jobId: number }) {
  const [found, setFound] = useState<Partial<Record<Kind, Found>>>({});
  const [errors, setErrors] = useState<Partial<Record<Kind, string>>>({});
  const [busy, setBusy] = useState<Partial<Record<Kind, boolean>>>({});

  async function find(kind: Kind) {
    setBusy((old) => ({ ...old, [kind]: true }));
    setErrors((old) => ({ ...old, [kind]: "" }));
    try {
      const data = await request<{ seals?: Mark[]; signatures?: Mark[]; truncated: boolean }>(`/ocr/${kind}/${jobId}`, { method: "POST" });
      setFound((old) => ({ ...old, [kind]: { marks: data.seals ?? data.signatures ?? [], truncated: data.truncated } }));
    } catch (e) {
      setErrors((old) => ({ ...old, [kind]: (e as Error).message }));
    }
    setBusy((old) => ({ ...old, [kind]: false }));
  }

  return (
    <section className="marks" aria-labelledby="mark-title">
      <h2 id="mark-title">Con dấu và chữ ký</h2>
      <div className="actions">
        {(["seal", "signature"] as const).map((kind) => (
          <button key={kind} className="secondary" disabled={busy[kind]} onClick={() => find(kind)}>
            {busy[kind] ? `Đang tìm ${KINDS[kind].name}…` : KINDS[kind].button}
          </button>
        ))}
      </div>
      {(["seal", "signature"] as const).map((kind) => {
        const result = found[kind];
        const { name, none, note } = KINDS[kind];
        return (
          <div key={kind}>
            {errors[kind] && <p className="error" role="alert">{errors[kind]}</p>}
            <p role="status">{result && (result.marks.length ? `Thấy ${result.marks.length} vùng giống ${name}.` : none)}</p>
            <div className="actions">
              {result?.marks.map((mark, i) => (
                <figure key={i}>
                  <img className="crop" src={mark.image} alt={`${name} ${i + 1}`} />
                  <figcaption>Trang {mark.page}{mark.color && `, dấu màu ${mark.color}`}</figcaption>
                </figure>
              ))}
            </div>
            {result?.truncated && <small>Tài liệu quá lớn, mới tìm một phần.</small>}
            {result && <small>{note}</small>}
          </div>
        );
      })}
    </section>
  );
}
