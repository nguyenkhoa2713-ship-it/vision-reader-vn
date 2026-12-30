import { type PointerEvent, useEffect, useRef, useState } from "react";

const SIZE = 280;

// Bảng vẽ một chữ số: nét đen trên nền trắng, mỗi lần nhấc bút thì gửi ảnh PNG ra ngoài
export function DrawPad({ disabled, onChange }: { disabled: boolean; onChange: (file: File | null) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const last = useRef<[number, number] | null>(null);
  const [empty, setEmpty] = useState(true);

  function clear() {
    const context = canvas.current!.getContext("2d")!;
    context.fillStyle = "#fff";
    context.fillRect(0, 0, SIZE, SIZE);
    last.current = null;
    setEmpty(true);
    onChange(null);
  }

  useEffect(clear, []);

  // toạ độ trên canvas, kể cả khi canvas bị thu nhỏ trên màn hình hẹp
  function point(event: PointerEvent<HTMLCanvasElement>): [number, number] {
    const element = event.currentTarget;
    const box = element.getBoundingClientRect();
    return [
      ((event.clientX - box.left - element.clientLeft) * SIZE) / element.clientWidth,
      ((event.clientY - box.top - element.clientTop) * SIZE) / element.clientHeight,
    ];
  }

  function line(from: [number, number], to: [number, number]) {
    const context = canvas.current!.getContext("2d")!;
    context.strokeStyle = "#000";
    context.lineWidth = 20;
    context.lineCap = context.lineJoin = "round";
    context.beginPath();
    context.moveTo(...from);
    context.lineTo(...to);
    context.stroke();
  }

  function down(event: PointerEvent<HTMLCanvasElement>) {
    if (disabled || event.button !== 0 || !event.isPrimary) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    last.current = point(event);
    line(last.current, last.current); // chấm một điểm
    setEmpty(false);
  }

  function move(event: PointerEvent<HTMLCanvasElement>) {
    if (!last.current || !event.isPrimary) return;
    const next = point(event);
    line(last.current, next);
    last.current = next;
  }

  function up(event: PointerEvent<HTMLCanvasElement>) {
    if (!last.current || !event.isPrimary) return;
    last.current = null;
    canvas.current!.toBlob((blob) => blob && onChange(new File([blob], "ve-tay.png", { type: "image/png" })), "image/png");
  }

  return (
    <div className="drawpad">
      <canvas ref={canvas} width={SIZE} height={SIZE} role="img" aria-label="Bảng vẽ một chữ số"
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} />
      <button type="button" className="link" disabled={disabled || empty} onClick={clear}>Xoá, vẽ lại</button>
    </div>
  );
}
