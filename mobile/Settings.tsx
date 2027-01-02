import { useEffect, useState } from "react";
import { Segmented } from "./ui";
import { c } from "./theme";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, type TextInputProps, View } from "react-native";
import { request } from "./api";
import { ApiKeys } from "./ApiKeys";
import { Webhook } from "./Webhook";

type Pass = { plate: string; owner: string; start_date: string; end_date: string };
type Block = { plate: string; reason: string };

const PRICES = [
  ["free_minutes", "Số phút miễn phí"],
  ["block_minutes", "Mỗi lượt tính tiền dài (phút)"],
  ["price_per_block", "Giá mỗi lượt tính tiền (đ)"],
  ["overnight_fee", "Phụ thu qua đêm (đ, 0 = không)"],
  ["daily_max", "Trần mỗi 24 giờ (đ, 0 = không)"],
  ["capacity", "Sức chứa bãi (số chỗ, 0 = không giới hạn)"],
] as const;

const day = (offset: number) => new Date(Date.now() + 7 * 3600e3 + offset * 86400e3).toISOString().slice(0, 10);
const isDate = (v: string) => /^\d{4}-\d{2}-\d{2}$/.test(v) && !isNaN(Date.parse(v)) && new Date(v).toISOString().startsWith(v);
const clean = (v: string) => v.toUpperCase().replace(/[^A-Z0-9]/g, "");
const checked = (v: string) => {
  const plate = clean(v);
  if (plate.length < 5 || plate.length > 12) throw new Error("Biển số phải có 5 đến 12 chữ và số.");
  return plate;
};

function Field({ label, ...props }: TextInputProps & { label: string }) {
  return <View style={s.field}>
    <Text style={s.label}>{label}</Text>
    <TextInput style={s.input} accessibilityLabel={label} autoCorrect={false} {...props} />
  </View>;
}

function Action({ title, onPress, disabled, danger }: { title: string; onPress: () => void; disabled: boolean; danger?: boolean }) {
  return <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress} style={[s.button, danger && s.danger, disabled && s.off]}>
    <Text style={[s.buttonText, danger && s.dangerText]}>{title}</Text>
  </Pressable>;
}

export function Settings() {
  const [part, setPart] = useState<"price" | "pass" | "block" | "api">("price");
  const [price, setPrice] = useState<Record<string, string>>();
  const [passes, setPasses] = useState<Pass[]>([]);
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [plate, setPlate] = useState("");
  const [note, setNote] = useState("");
  const [from, setFrom] = useState(day(0));
  const [to, setTo] = useState(day(30));
  const [asking, setAsking] = useState("");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);

  async function run(work: () => Promise<string>) {
    setBusy(true); setStatus("Đang xử lý…");
    try { setStatus(await work()); }
    catch (e) { setStatus((e as Error).message); }
    finally { setBusy(false); }
  }

  const load = async () => {
    const config = await request<Record<string, number>>("/parking/config");
    setPrice(Object.fromEntries(PRICES.map(([k]) => [k, String(config[k])])));
    setPasses(await request<Pass[]>("/parking/passes"));
    setBlocks(await request<Block[]>("/parking/blocks"));
    setLoaded(true);
    return "";
  };
  useEffect(() => { run(load); }, []);

  const put = (path: string, body: unknown) => request(path, { method: "PUT", body: JSON.stringify(body) });

  const savePrice = () => run(async () => {
    const body = Object.fromEntries(PRICES.map(([k, label]) => {
      if (!/^\d+$/.test(price![k])) throw new Error(`"${label}" phải là số nguyên, không có dấu chấm.`);
      return [k, Number(price![k])];
    }));
    if (body.block_minutes < 1) throw new Error("Mỗi lượt tính tiền phải dài ít nhất 1 phút.");
    await put("/parking/config", body);
    return "Đã lưu bảng giá.";
  });

  const savePass = () => run(async () => {
    if (!isDate(from) || !isDate(to)) throw new Error("Ngày phải có dạng năm-tháng-ngày, ví dụ 2027-01-31.");
    if (to < from) throw new Error("Ngày hết hạn đang trước ngày bắt đầu.");
    await put("/parking/passes", { plate: checked(plate), owner: note.trim(), start_date: from, end_date: to });
    setPlate(""); setNote(""); await load();
    return "Đã lưu vé tháng.";
  });

  const saveBlock = () => run(async () => {
    await put("/parking/blocks", { plate: checked(plate), reason: note.trim() });
    setPlate(""); setNote(""); await load();
    return "Đã chặn biển số.";
  });

  const remove = (kind: "passes" | "blocks", target: string) => {
    if (asking !== target) return setAsking(target);
    setAsking("");
    run(async () => {
      await request(`/parking/${kind}/${target}`, { method: "DELETE" });
      await load();
      return "Đã xóa.";
    });
  };

  const rows = (kind: "passes" | "blocks", list: { plate: string; detail: string }[]) => list.length
    ? list.map(row => <View key={row.plate} style={s.row}>
        <View style={s.grow}><Text style={s.plate}>{row.plate}</Text><Text style={s.small}>{row.detail}</Text></View>
        <Action danger disabled={busy} title={asking === row.plate ? "Bấm lần nữa" : "Xóa"} onPress={() => remove(kind, row.plate)} />
      </View>)
    : <Text style={s.small}>{loaded ? "Danh sách đang trống." : busy ? "Đang tải…" : "Chưa tải được danh sách."}</Text>;

  const message = !!status && <Text style={s.status} accessibilityLiveRegion="polite">{status}</Text>;
  const priceFields = (from: number, to: number) => PRICES.slice(from, to).map(([k, label]) => <Field key={k} label={label} keyboardType="number-pad" value={price![k]}
    onChangeText={v => setPrice({ ...price!, [k]: v })} />);

  return <ScrollView contentContainerStyle={s.body} keyboardShouldPersistTaps="handled">
    <Segmented options={[["price", "Bảng giá"], ["pass", "Vé tháng"], ["block", "Chặn biển"], ["api", "API Key"]] as const} value={part}
      onChange={key => { setPart(key); setPlate(""); setNote(""); setStatus(""); setAsking(""); }} />
    {part === "price" && (price ? <>
      <Text style={s.group}>Tính tiền theo lượt</Text>
      {priceFields(0, 3)}
      <Text style={s.group}>Phụ thu và giới hạn</Text>
      {priceFields(3, PRICES.length)}
      <Action title="Lưu bảng giá" disabled={busy} onPress={savePrice} />
      {message}
    </> : <>
      {message}
      {!busy && <Action title="Tải lại" disabled={busy} onPress={() => run(load)} />}
    </>)}
    {part === "api" && <><ApiKeys /><Webhook /></>}
    {(part === "pass" || part === "block") && <>
      <Field label="Biển số" autoCapitalize="characters" maxLength={15} value={plate} onChangeText={v => setPlate(v.toUpperCase())} />
      <Field label={part === "pass" ? "Chủ xe" : "Lý do"} maxLength={part === "pass" ? 100 : 200} value={note} onChangeText={setNote} />
    </>}
    {part === "pass" && <>
      <Field label="Từ ngày (năm-tháng-ngày)" value={from} onChangeText={setFrom} />
      <Field label="Đến hết ngày" value={to} onChangeText={setTo} />
      <Action title="Lưu vé tháng" disabled={busy || !plate} onPress={savePass} />
      {message}
      {rows("passes", passes.map(p => ({ plate: p.plate, detail: `${p.owner || "Không ghi tên"} · ${p.start_date} → ${p.end_date}` })))}
    </>}
    {part === "block" && <>
      <Action title="Chặn biển này" disabled={busy || !plate} onPress={saveBlock} />
      {message}
      {rows("blocks", blocks.map(b => ({ plate: b.plate, detail: b.reason || "Không ghi lý do" })))}
    </>}
  </ScrollView>;
}

const s = StyleSheet.create({
  body: { padding: 20, gap: 14 },
  group: { fontSize: 18, fontWeight: "800", color: c.black, marginTop: 6 },
  field: { gap: 6 },
  label: { fontSize: 14, fontWeight: "600", color: c.ink },
  input: { backgroundColor: c.surface, borderWidth: 1, borderColor: c.field, borderRadius: 10, padding: 14, fontSize: 16, color: c.ink },
  button: { minHeight: 48, alignItems: "center", justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, backgroundColor: c.blue },
  buttonText: { color: c.surface, fontSize: 16, fontWeight: "700" },
  danger: { backgroundColor: "#fbdcda" },
  dangerText: { color: "#8f1d14" },
  off: { opacity: 0.5 },
  status: { fontSize: 16, color: c.ink },
  row: { flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: c.surface, borderRadius: 10, padding: 12 },
  grow: { flex: 1 },
  plate: { fontSize: 18, fontWeight: "800", color: c.black },
  small: { fontSize: 14, color: c.muted },
});
