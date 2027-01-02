import { useEffect, useState } from "react";
import { c } from "./theme";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { request } from "./api";

type Key = { id: number; name: string; prefix: string };

export function ApiKeys() {
  const [keys, setKeys] = useState<Key[]>([]);
  const [name, setName] = useState("");
  const [fresh, setFresh] = useState("");
  const [asking, setAsking] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);

  async function run(work: () => Promise<unknown>) {
    setBusy(true); setError("");
    try { await work(); setKeys(await request<Key[]>("/api-keys")); setLoaded(true); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }
  useEffect(() => { run(async () => {}); }, []);

  const create = () => run(async () => {
    const made = await request<{ key: string }>("/api-keys", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
    setFresh(made.key); setName("");
  });

  const revoke = (id: number) => {
    if (asking !== id) return setAsking(id);
    setAsking(0); setFresh("");
    run(() => request(`/api-keys/${id}`, { method: "DELETE" }));
  };

  return <View style={s.box}>
    <Text style={s.small}>Khóa cho hệ thống khác gửi file và lấy kết quả. Đổi mật khẩu sẽ thu hồi mọi khóa.</Text>
    <TextInput style={s.input} accessibilityLabel="Tên khóa" placeholder="Tên khóa, ví dụ: web kho" maxLength={50} value={name} onChangeText={setName} />
    <Pressable accessibilityRole="button" disabled={busy || !name.trim()} style={[s.button, (busy || !name.trim()) && s.off]} onPress={create}>
      <Text style={s.buttonText}>Tạo khóa</Text>
    </Pressable>
    {!!error && <Text style={s.error}>{error}</Text>}
    {!!fresh && <View style={s.row}>
      <View style={s.grow}>
        <Text style={s.small}>Chép ngay, khóa chỉ hiện một lần:</Text>
        <Text style={s.key} selectable>{fresh}</Text>
      </View>
    </View>}
    {!keys.length && <Text style={s.small}>{loaded ? "Chưa có khóa nào." : busy ? "Đang tải…" : "Chưa tải được danh sách khóa."}</Text>}
    {keys.map(k => <View key={k.id} style={s.row}>
      <View style={s.grow}><Text style={s.name}>{k.name}</Text><Text style={s.small}>{k.prefix}…</Text></View>
      <Pressable accessibilityRole="button" disabled={busy} style={s.danger} onPress={() => revoke(k.id)}>
        <Text style={s.error}>{asking === k.id ? "Bấm lần nữa" : "Thu hồi"}</Text>
      </Pressable>
    </View>)}
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 14 },
  input: { backgroundColor: c.surface, borderWidth: 1, borderColor: c.field, borderRadius: 10, padding: 14, fontSize: 16, color: c.ink },
  button: { minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: 10, backgroundColor: c.blue },
  buttonText: { color: c.surface, fontSize: 16, fontWeight: "700" },
  off: { opacity: 0.5 },
  row: { flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: c.surface, borderRadius: 10, padding: 12 },
  grow: { flex: 1 },
  name: { fontSize: 16, fontWeight: "700", color: c.black },
  key: { fontSize: 15, color: c.black },
  small: { fontSize: 14, color: c.muted },
  danger: { minHeight: 44, justifyContent: "center", paddingHorizontal: 14, borderRadius: 10, backgroundColor: "#fbdcda" },
  error: { fontSize: 14, color: "#8f1d14" },
});
