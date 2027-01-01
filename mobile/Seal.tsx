import { useState } from "react";
import { c } from "./theme";
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from "react-native";
import { request } from "./api";

type Data = { seals: { page: number; color: string; image: string }[]; truncated: boolean };

export function Seal({ jobId }: { jobId: number }) {
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function find() {
    if (busy) return;
    setBusy(true); setError("");
    try { setData(await request<Data>(`/ocr/seal/${jobId}`, { method: "POST" })); }
    catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  return <View style={s.box}>
    <Pressable accessibilityRole="button" disabled={busy} style={s.button} onPress={find}>
      <Text style={s.label}>Tìm con dấu</Text>
    </Pressable>
    {busy && <ActivityIndicator color={c.blue} />}
    {!!error && <Text style={s.warn}>{error}</Text>}
    {data && <Text style={s.title}>{data.seals.length ? `Thấy ${data.seals.length} vùng giống con dấu` : "Không thấy con dấu đỏ hoặc xanh"}</Text>}
    {data?.seals.map((seal, i) => <View key={i} style={s.box}>
      <Text style={s.title}>Trang {seal.page}, dấu màu {seal.color}</Text>
      <Image source={{ uri: seal.image }} style={s.image} resizeMode="contain" accessibilityLabel={`Con dấu ${i + 1}`} />
    </View>)}
    {data?.truncated && <Text style={s.warn}>Tài liệu quá lớn, mới tìm một phần.</Text>}
    {data && <Text style={s.warn}>Chỉ tìm theo màu và hình dạng, không xác định dấu thật hay giả.</Text>}
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 8 },
  image: { width: 180, height: 180 },
  button: { minHeight: 44, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: c.blue },
  label: { fontSize: 14, fontWeight: "600", color: c.blue },
  title: { fontSize: 14, fontWeight: "600", color: c.ink },
  warn: { fontSize: 14, color: c.warnText },
});
