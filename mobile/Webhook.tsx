import { useEffect, useState } from "react";
import { c } from "./theme";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { request } from "./api";

export function Webhook() {
  const [saved, setSaved] = useState("");
  const [url, setUrl] = useState("");
  const [secret, setSecret] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);

  async function run(work: () => Promise<void>) {
    setBusy(true); setError("");
    try { await work(); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  useEffect(() => { run(async () => { setSaved((await request<{ url: string | null }>("/webhook")).url ?? ""); setLoaded(true); }); }, []);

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
    <Text style={s.small}>{saved ? `Đang dùng: ${saved}` : loaded ? "Chưa đăng ký." : busy ? "Đang tải…" : "Chưa kiểm tra được đăng ký."}</Text>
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
  title: { fontSize: 18, fontWeight: "800", color: c.black },
  input: { backgroundColor: c.surface, borderWidth: 1, borderColor: c.field, borderRadius: 10, padding: 14, fontSize: 16, color: c.ink },
  button: { minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: 10, backgroundColor: c.blue },
  buttonText: { color: c.surface, fontSize: 16, fontWeight: "700" },
  off: { opacity: 0.5 },
  small: { fontSize: 14, color: c.muted },
  secret: { fontSize: 15, color: c.black },
  danger: { minHeight: 44, alignItems: "center", justifyContent: "center", borderRadius: 10, backgroundColor: "#fbdcda" },
  error: { fontSize: 14, color: "#8f1d14" },
});
