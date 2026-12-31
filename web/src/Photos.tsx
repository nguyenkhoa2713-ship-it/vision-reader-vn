import { useEffect, useState } from "react";

type Props = { session: { id: number; plate: string; photos: string[] }; load: (path: string) => Promise<Blob>; onClose: () => void };
const names: Record<string, string> = { in: "Lúc vào", out: "Lúc ra" };

export function Photos({ session, load, onClose }: Props) {
  const [urls, setUrls] = useState<[string, string][]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    let closed = false;
    const made: string[] = [];
    Promise.all(session.photos.map(async side => {
      const url = URL.createObjectURL(await load(`/parking/sessions/${session.id}/photo/${side}`));
      made.push(url);
      return [side, url] as [string, string];
    })).then(done => { if (!closed) setUrls(done); }, (e: Error) => { if (!closed) setError(e.message); });
    return () => { closed = true; made.forEach(url => URL.revokeObjectURL(url)); };
  }, []);

  return <div className="upload">
    <h2>Ảnh xe {session.plate}</h2>
    {error && <p role="alert" className="error">{error}</p>}
    <div className="field-grid">{urls.map(([side, url]) => <figure key={side} style={{ margin: 0 }}>
      <img src={url} alt={`${names[side]}, xe ${session.plate}`} style={{ maxWidth: "100%" }} />
      <figcaption>{names[side]}</figcaption>
    </figure>)}</div>
    <button type="button" className="link" onClick={onClose}>Đóng ảnh</button>
  </div>;
}
