import { useEffect, useRef, useState } from "react";

// Có chữ riêng của tiếng Việt thì đọc giọng Việt, kể cả khi lẫn vài từ tiếng Anh (giống app mobile)
function langOf(text: string) {
  const vietnamese = /[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/i.test(text.normalize("NFC"));
  return !vietnamese && /\b(the|and|of)\b/i.test(text) ? "en-US" : "vi-VN";
}

export function Speak({ text }: { text: string }) {
  const [speaking, setSpeaking] = useState(false);
  const [message, setMessage] = useState("");
  const turn = useRef(0); // bỏ qua sự kiện đến muộn của lượt đọc cũ
  const synth = window.speechSynthesis;

  useEffect(() => () => { turn.current++; synth?.cancel(); }, []);
  if (!synth) return null;

  function stop() {
    turn.current++;
    synth.cancel();
    setSpeaking(false);
  }

  function start() {
    stop();
    setMessage("");
    // chia nhỏ vì Chrome hay tự ngắt câu đọc quá dài
    const lines = text.split("\n").flatMap((line) => line.match(/.{1,180}(\s|$)|\S+/g) ?? [])
      .filter((line) => /[\p{L}\p{N}]/u.test(line));
    if (!lines.length) return;
    const lang = langOf(text);
    const voices = synth.getVoices();
    const voice = voices.find((v) => v.lang.replace("_", "-").startsWith(lang.slice(0, 2)));
    if (voices.length && !voice) {
      setMessage(`Máy này chưa có giọng đọc ${lang === "vi-VN" ? "tiếng Việt" : "tiếng Anh"}. Hãy cài thêm trong cài đặt của hệ điều hành.`);
      return;
    }
    const mine = turn.current;
    const end = () => { if (turn.current === mine) setSpeaking(false); };
    lines.forEach((line, i) => {
      const utterance = new SpeechSynthesisUtterance(line);
      utterance.lang = lang;
      if (voice) utterance.voice = voice;
      utterance.onerror = end;
      if (i === lines.length - 1) utterance.onend = end;
      synth.speak(utterance);
    });
    setSpeaking(true);
  }

  return <>
    <button type="button" className="secondary" onClick={speaking ? stop : start}>
      {speaking ? "Dừng đọc" : "Đọc thành tiếng"}
    </button>
    {message && <small className="error" role="alert">{message}</small>}
  </>;
}
