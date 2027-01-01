import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { request } from "./api";

export function Webhook() {
  const [saved, setSaved] = useState("");
  const [url, setUrl] = useState("");
  const [secret, setSecret] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(work: () => Promise<void>) {
    setBusy(true); setError("");
    try { await work(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  useEffect(() => { run(async () => setSaved((await request<{ url: string | null }>("/webhook")).url ?? "")); }, []);

  const save = () => run(async () => {
    const made = await request<{ url: string; secret: string }>("/webhook", { method: "PUT", body: JSON.stringify({ url: url.trim() }) });
    setSaved(made.url); setSecret(made.secret); setUrl("");
  });
  const remove = () => run(async () => {
    await request("/webhook", { method: "DELETE" });
    setSaved(""); setSecret("");
  });

  return <View style={s.box}>
    <Text style={s.title}>Webhook</Text>
    <Text style={s.small}>Khi đọc xong, máy chủ gửi mã công việc và trạng thái tới địa chỉ này.</Text>
    <Text style={s.small}>{saved ? `Đang dùng: ${saved}` : "Chưa đăng ký."}</Text>
    <TextInput style={s.input} accessibilityLabel="Địa chỉ webhook" placeholder="https://…" autoCapitalize="none" autoCorrect={false} keyboardType="url" value={url} onChangeText={setUrl} />
    <Pressable accessibilityRole="button" disabled={busy || !url.trim()} style={[s.button, (busy || !url.trim()) && s.off]} onPress={save}>
      <Text style={s.buttonText}>Lưu webhook</Text>
    </Pressable>
    {!!saved && <Pressable accessibilityRole="button" disabled={busy} style={s.danger} onPress={remove}>
      <Text style={s.error}>Xóa webhook</Text>
    </Pressable>}
    {!!error && <Text style={s.error}>{error}</Text>}
    {!!secret && <View>
      <Text style={s.small}>Mã bí mật để kiểm tra chữ ký, chỉ hiện một lần:</Text>
      <Text style={s.secret} selectable>{secret}</Text>
    </View>}
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 14 },
  title: { fontSize: 18, fontWeight: "800", color: "#111827" },
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: "#aab2c2", borderRadius: 10, padding: 14, fontSize: 16, color: "#13203c" },
  button: { minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: 10, backgroundColor: "#1d4ed8" },
  buttonText: { color: "#fff", fontSize: 16, fontWeight: "700" },
  off: { opacity: 0.5 },
  small: { fontSize: 14, color: "#56617a" },
  secret: { fontSize: 15, color: "#111827" },
  danger: { minHeight: 44, alignItems: "center", justifyContent: "center", borderRadius: 10, backgroundColor: "#fbdcda" },
  error: { fontSize: 14, color: "#8f1d14" },
});
