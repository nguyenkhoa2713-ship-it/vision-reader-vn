import { useState } from "react";
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from "react-native";
import { request } from "./api";

type Data = { signatures: { page: number; image: string }[]; truncated: boolean };

export function Signature({ jobId }: { jobId: number }) {
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function find() {
    if (busy) return;
    setBusy(true); setError("");
    try { setData(await request<Data>(`/ocr/signature/${jobId}`, { method: "POST" })); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  return <View style={s.box}>
    <Pressable accessibilityRole="button" disabled={busy} style={s.button} onPress={find}>
      <Text style={s.label}>Tìm chữ ký</Text>
    </Pressable>
    {busy && <ActivityIndicator color="#1d4ed8" />}
    {!!error && <Text style={s.warn}>{error}</Text>}
    {data && <Text style={s.title}>{data.signatures.length ? `Thấy ${data.signatures.length} vùng giống chữ ký` : "Không thấy chữ ký"}</Text>}
    {data?.signatures.map((item, i) => <View key={i} style={s.box}>
      <Text style={s.title}>Trang {item.page}</Text>
      <Image source={{ uri: item.image }} style={s.image} resizeMode="contain" accessibilityLabel={`Chữ ký ${i + 1}`} />
    </View>)}
    {data?.truncated && <Text style={s.warn}>Tài liệu quá lớn, mới tìm một phần.</Text>}
    {data && <Text style={s.warn}>Chỉ tìm vị trí, không xác minh chữ ký của ai hay thật giả.</Text>}
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 8 },
  image: { width: 180, height: 180 },
  button: { minHeight: 44, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: "#1d4ed8" },
  label: { fontSize: 14, fontWeight: "600", color: "#1d4ed8" },
  title: { fontSize: 14, fontWeight: "600", color: "#13203c" },
  warn: { fontSize: 14, color: "#7a5200" },
});
