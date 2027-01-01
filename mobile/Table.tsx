import { useState } from "react";
import { c } from "./theme";
import { ActivityIndicator, Pressable, ScrollView, Share, StyleSheet, Text, View } from "react-native";
import { request } from "./api";

type Data = { tables: { page: number; rows: string[][] }[]; truncated: boolean };

export function Table({ jobId }: { jobId: number }) {
  const [data, setData] = useState<Data>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function read() {
    if (busy) return;
    setBusy(true); setError("");
    try {
      setData(await request<Data>(`/ocr/table/${jobId}`, { method: "POST" }));
    } catch (e) { setError((e as Error).message); }
    finally { setBusy(false); }
  }

  const button = (title: string, onPress: () => void) =>
    <Pressable accessibilityRole="button" disabled={busy} style={s.button} onPress={onPress}>
      <Text style={s.label}>{title}</Text>
    </Pressable>;

  return <View style={s.box}>
    {button("Đọc bảng", read)}
    {busy && <ActivityIndicator color={c.blue} />}
    {!!error && <Text style={s.warn}>{error}</Text>}
    {data?.tables.map((table, n) => <View key={n} style={s.box}>
      <Text style={s.title}>Bảng {n + 1} (trang {table.page})</Text>
      <ScrollView horizontal>
        <View>
          {table.rows.map((row, i) => <View key={i} style={s.row}>
            {row.map((cell, j) => <Text key={j} style={s.cell} selectable>{cell}</Text>)}
          </View>)}
        </View>
      </ScrollView>
      {button(`Chia sẻ bảng ${n + 1}`, () => Share.share({ message: table.rows.map(r => r.join("\t")).join("\n") }))}
    </View>)}
    {data?.truncated && <Text style={s.warn}>Tài liệu quá lớn, mới đọc một phần.</Text>}
    {data && <Text style={s.warn}>Chữ và số trong bảng có thể đọc sai, hãy so lại với giấy.</Text>}
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 8 },
  row: { flexDirection: "row" },
  cell: { width: 120, padding: 6, borderWidth: 0.5, borderColor: c.field, fontSize: 14, color: c.ink },
  button: { minHeight: 44, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: c.blue },
  label: { fontSize: 14, fontWeight: "600", color: c.blue },
  title: { fontSize: 14, fontWeight: "600", color: c.ink },
  warn: { fontSize: 14, color: c.warnText },
});
