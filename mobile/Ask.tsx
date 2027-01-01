import { useEffect, useRef, useState } from "react";
import { c } from "./theme";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { request } from "./api";

type Reply = { answer: string; quote: string; truncated: boolean; translated?: boolean; parts?: number };
type Part = { translation: string; truncated: boolean; parts?: number };
type Job = { kind: "translate"; target: "en" | "vi" } | { kind: "ask"; question: string };
type Progress = { job: Job; done: string[]; total: number };

export function Ask({ jobId }: { jobId: number }) {
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<Reply>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState<Progress>();
  const [waiting, setWaiting] = useState(0);
  // Rời màn hình thì không gọi tiếp các phần còn lại
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  // Máy chủ giới hạn số lần gọi mỗi phút: đợi rồi tự gọi lại, rời màn hình thì thôi
  async function call<T>(path: string, body: object): Promise<T> {
    for (let tries = 0; ; tries++) {
      try {
        return await request<T>(path, { method: "POST", body: JSON.stringify(body) });
      } catch (e) {
        if ((e as { code?: string }).code !== "AI_TOO_MANY" || tries >= 3 || !alive.current) throw e;
        for (let left = 60; left > 0 && alive.current; left--) {
          setWaiting(left);
          await new Promise(done => setTimeout(done, 1000));
        }
        setWaiting(0);
        if (!alive.current) throw e;
      }
    }
  }

  // Chạy lần lượt từng phần. Lỗi giữa chừng thì giữ phần đã xong để bấm "Làm tiếp"
  async function run(job: Job, done: string[] = []) {
    if (busy) return;
    setBusy(true); setError("");
    if (!done.length) { setReply(undefined); setProgress(undefined); }
    try {
      let more = true;
      while (more && alive.current) {
        const part = done.length;
        const r = job.kind === "translate"
          ? await call<Part>("/ai/translate", { job_id: jobId, target: job.target, part })
          : await call<Reply>("/ai/ask", { job_id: jobId, question: job.question, part });
        const total = r.parts ?? 1;
        const piece = "translation" in r ? r.translation : total > 1 ? `Phần ${part + 1}/${total}:\n${r.answer}` : r.answer;
        done = [...done, piece];
        more = done.length < total;
        setReply({
          answer: done.join(job.kind === "translate" ? "\n" : "\n\n"),
          quote: "quote" in r && total === 1 ? r.quote : "",
          // máy chủ cũ không trả parts: giữ nguyên cảnh báo của nó
          truncated: (r.parts === undefined || (job.kind === "ask" && !!job.question)) && r.truncated,
          translated: job.kind === "translate",
        });
        setProgress(more ? { job, done, total } : undefined);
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
      accessibilityLabel="Câu hỏi về tài liệu" placeholder="Ví dụ: Tổng tiền là bao nhiêu?" placeholderTextColor={c.hint} />
    <View style={s.row}>
      {button("Hỏi", () => run({ kind: "ask", question: question.trim() }), busy || !question.trim())}
      {button("Tóm tắt", () => run({ kind: "ask", question: "" }))}
    </View>
    <View style={s.row}>
      {button("Dịch sang Anh", () => run({ kind: "translate", target: "en" }))}
      {button("Dịch sang Việt", () => run({ kind: "translate", target: "vi" }))}
    </View>
    {busy && <><ActivityIndicator color={c.blue} /><Text style={s.small}>Đang suy nghĩ, lần đầu có thể lâu…</Text></>}
    {progress && <Text style={s.small}>Đã xong {progress.done.length}/{progress.total} phần</Text>}
    {waiting > 0 && <Text style={s.small}>Đang chờ {waiting} giây để gọi AI tiếp…</Text>}
    {!!error && <Text style={s.warn}>{error}</Text>}
    {progress && !busy && <View style={s.row}>{button("Làm tiếp", () => run(progress.job, progress.done))}</View>}
    {reply && <>
      <Text style={s.text} selectable>{reply.answer}</Text>
      {!!reply.quote && <Text style={s.quote} selectable>Căn cứ: “{reply.quote}”</Text>}
      {reply.truncated && <Text style={s.warn}>Tài liệu dài, AI chỉ {reply.translated ? "dịch phần đầu" : "đọc các đoạn liên quan"}.</Text>}
      <Text style={s.warn}>AI có thể trả lời sai, hãy so lại với giấy tờ.</Text>
    </>}
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 8 },
  row: { flexDirection: "row", gap: 8 },
  input: { borderWidth: 1, borderColor: c.field, borderRadius: 10, padding: 12, fontSize: 16, color: c.ink },
  button: { minHeight: 44, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: c.blue },
  off: { opacity: 0.4 },
  label: { fontSize: 14, fontWeight: "600", color: c.blue },
  text: { fontSize: 16, lineHeight: 24, color: c.ink },
  quote: { fontSize: 14, color: c.muted, fontStyle: "italic" },
  small: { fontSize: 13, color: c.muted },
  warn: { fontSize: 14, color: c.warnText },
});
