import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { request } from "./api";

type Reply = { answer: string; quote: string; truncated: boolean; translated?: boolean };
type Part = { translation: string; truncated: boolean; parts?: number };
type Progress = { target: "en" | "vi"; done: string[]; total: number };

export function Ask({ jobId }: { jobId: number }) {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<Reply>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<Progress>();
  // Rời màn hình thì không gọi tiếp các phần còn lại
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  async function send(q: string) {
    if (busy) return;
    setBusy(true); setReply(undefined); setError(""); setProgress(undefined);
    try {
      setReply(await request<Reply>("/ai/ask", { method: "POST", body: JSON.stringify({ job_id: jobId, question: q }) }));
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  // Dịch lần lượt từng phần. Lỗi giữa chừng thì giữ phần đã dịch để bấm "Dịch tiếp"
  async function translate(target: "en" | "vi", done: string[] = []) {
    if (busy) return;
    setBusy(true); setError("");
    if (!done.length) { setReply(undefined); setProgress(undefined); }
    try {
      let more = true;
      while (more && alive.current) {
        const r = await request<Part>("/ai/translate", { method: "POST", body: JSON.stringify({ job_id: jobId, target, part: done.length }) });
        done = [...done, r.translation];
        const total = r.parts ?? 1;
        more = done.length < total;
        setReply({ answer: done.join("\n"), quote: "", truncated: r.parts === undefined && r.truncated, translated: true });
        setProgress(more ? { target, done, total } : undefined);
      }
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  const button = (title: string, onPress: () => void, off = busy) =>
    <Pressable accessibilityRole="button" accessibilityState={{ disabled: off }} disabled={off} style={[s.button, off && s.off]} onPress={onPress}>
      <Text style={s.label}>{title}</Text>
    </Pressable>;

  return <View style={s.box}>
    <Text style={s.small}>Hỏi đáp và dịch tài liệu (AI chạy trên máy chủ)</Text>
    <TextInput style={s.input} value={question} onChangeText={setQuestion} maxLength={500}
      accessibilityLabel="Câu hỏi về tài liệu" placeholder="Ví dụ: Tổng tiền là bao nhiêu?" placeholderTextColor="#7b859b" />
    <View style={s.row}>
      {button("Hỏi", () => send(question.trim()), busy || !question.trim())}
      {button("Tóm tắt", () => send(""))}
    </View>
    <View style={s.row}>
      {button("Dịch sang Anh", () => translate("en"))}
      {button("Dịch sang Việt", () => translate("vi"))}
    </View>
    {busy && <><ActivityIndicator color="#1d4ed8" /><Text style={s.small}>Đang suy nghĩ, lần đầu có thể lâu…</Text></>}
    {progress && <Text style={s.small}>Đã dịch {progress.done.length}/{progress.total} phần</Text>}
    {!!error && <Text style={s.warn}>{error}</Text>}
    {progress && !busy && <View style={s.row}>{button("Dịch tiếp", () => translate(progress.target, progress.done))}</View>}
    {reply && <>
      <Text style={s.text} selectable>{reply.answer}</Text>
      {!!reply.quote && <Text style={s.quote} selectable>Căn cứ: “{reply.quote}”</Text>}
      {reply.truncated && <Text style={s.warn}>Tài liệu dài, AI chỉ {reply.translated ? "dịch phần đầu" : "đọc một phần"}.</Text>}
      <Text style={s.warn}>AI có thể trả lời sai, hãy so lại với giấy tờ.</Text>
    </>}
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 8 },
  row: { flexDirection: "row", gap: 8 },
  input: { borderWidth: 1, borderColor: "#aab2c2", borderRadius: 10, padding: 12, fontSize: 16, color: "#13203c" },
  button: { minHeight: 44, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: "#1d4ed8" },
  off: { opacity: 0.4 },
  label: { fontSize: 14, fontWeight: "600", color: "#1d4ed8" },
  text: { fontSize: 16, lineHeight: 24, color: "#13203c" },
  quote: { fontSize: 14, color: "#56617a", fontStyle: "italic" },
  small: { fontSize: 13, color: "#56617a" },
  warn: { fontSize: 14, color: "#7a5200" },
});
