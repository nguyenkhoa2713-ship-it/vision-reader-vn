import { useEffect, useState } from "react";
import { Segmented, State as Notice } from "./ui";
import { c } from "./theme";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { request } from "./api";
import { History as TextHistory } from "./Scan";

const STATES = { open: "Đang gửi", closed: "Đã ra", unmatched: "Ra không có lượt vào" };
type State = keyof typeof STATES;
type Session = { id: number; plate: string; time_in: string | null; time_out: string | null; fee: number | null };

const when = (time: string) => new Date(time).toLocaleString("vi-VN");

function Chip({ title, on, onPress }: { title: string; on: boolean; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityState={{ selected: on }} style={[s.chip, on && s.chipOn]} onPress={onPress}>
    <Text style={[s.chipText, on && s.chipTextOn]}>{title}</Text>
  </Pressable>;
}

function Sessions({ state }: { state: State }) {
  const [rows, setRows] = useState<Session[]>([]);
  const [page, setPage] = useState(1);
  const [more, setMore] = useState(false);
  const [status, setStatus] = useState("");
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let stale = false;
    setLoading(true); setStatus(""); setFailed(false);
    request<Session[]>(`/parking/sessions?state=${state}&page=${page}`).then(data => {
      if (stale) return;
      setRows(list => page === 1 ? data : [...list, ...data]);
      setMore(data.length === 20);
      setStatus(page === 1 && !data.length ? "Chưa có lượt nào." : "");
      setLoading(false);
    }, (e: Error) => { if (!stale) { setStatus(e.message); setFailed(true); setLoading(false); } });
    return () => { stale = true; };
  }, [state, page, attempt]);

  return <ScrollView contentContainerStyle={s.body}>
    {rows.map(row => <View key={row.id} style={s.card}>
      <Text style={s.plate}>{row.plate}</Text>
      {row.time_in && <Text style={s.text}>Vào: {when(row.time_in)}</Text>}
      {row.time_out && <Text style={s.text}>Ra: {when(row.time_out)}</Text>}
      {row.fee !== null && <Text style={s.text}>Phí: {row.fee.toLocaleString("vi-VN")} đ</Text>}
    </View>)}
    <Notice loading={loading} text={status} onRetry={failed ? () => setAttempt(attempt + 1) : undefined} />
    {more && !loading && !failed && <Chip title="Xem thêm" on={false} onPress={() => { setMore(false); setPage(page + 1); }} />}
  </ScrollView>;
}

export function History() {
  const [kind, setKind] = useState<"parking" | "text">("parking");
  const [state, setState] = useState<State>("open");

  return <View style={s.screen}>
    <View style={s.bar}><View style={{ flex: 1 }}>
      <Segmented options={[["parking", "Bãi xe"], ["text", "Quét chữ"]] as const} value={kind} onChange={setKind} />
    </View></View>
    {kind === "parking" && <View style={s.bar}><View style={{ flex: 1 }}>
      <Segmented options={Object.entries(STATES) as [State, string][]} value={state} onChange={setState} />
    </View></View>}
    {kind === "text" ? <TextHistory /> : <Sessions key={state} state={state} />}
  </View>;
}

const s = StyleSheet.create({
  screen: { flex: 1 },
  bar: { flexDirection: "row", flexWrap: "wrap", gap: 8, paddingHorizontal: 20, paddingTop: 12 },
  body: { padding: 20, gap: 14 },
  chip: { alignSelf: "flex-start", minHeight: 48, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: c.blue, backgroundColor: c.surface },
  chipOn: { backgroundColor: c.blue },
  chipText: { fontSize: 15, fontWeight: "600", color: c.blue },
  chipTextOn: { color: c.surface },
  card: { backgroundColor: c.surface, borderRadius: 10, padding: 14, gap: 4 },
  plate: { fontSize: 24, fontWeight: "800", color: c.black },
  text: { fontSize: 16, color: c.ink },
});
