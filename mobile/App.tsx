import { useEffect, useState } from "react";
import { c } from "./theme";
import { ActivityIndicator, Image, KeyboardAvoidingView, Pressable, ScrollView, StatusBar, StyleSheet, Text, TextInput, type TextInputProps, View } from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import * as ImagePicker from "expo-image-picker";
import { File } from "expo-file-system";
import { downloadImage, login, logout, request, restore } from "./api";
import { History } from "./History";
import { Scan } from "./Scan";
import { Settings } from "./Settings";

type Gate = { id: number; plate: string; fee: number | null; time_in: string | null };
type Parked = { id: number; plate: string; time_in: string; photos: string[] };
type Read = { items: { plate: string; confidence: number | null }[] };

const upload = (uri: string) => {
  const body = new FormData();
  body.append("file", new File(uri) as unknown as Blob, "bien-so.jpg");
  return body;
};

type Note = { tone: "ok" | "warn" | "error"; text: string } | null;
const ok = (text: string): Note => ({ tone: "ok", text });
const warn = (text: string): Note => ({ tone: "warn", text });

function Button({ title, onPress, disabled, dark }: { title: string; onPress: () => void; disabled?: boolean; dark?: boolean }) {
  return <View style={styles.buttonWrap}>
    <Pressable accessibilityRole="button" accessibilityState={{ disabled }} android_ripple={{ color: "#ffffff40" }}
      style={[styles.button, dark && styles.dark, disabled && styles.off]} onPress={onPress} disabled={disabled}>
      <Text style={[styles.buttonText, disabled && styles.offText]}>{title}</Text>
    </Pressable>
  </View>;
}

function Field({ label, ...props }: TextInputProps & { label: string }) {
  return <View style={styles.field}>
    <Text style={styles.label}>{label}</Text>
    <TextInput style={styles.input} accessibilityLabel={label} placeholderTextColor={c.hint} autoCapitalize="none" autoCorrect={false} {...props} />
  </View>;
}

export default function App() {
  const [signedIn, setSignedIn] = useState(false);
  const [server, setServer] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [plate, setPlate] = useState("");
  const [photo, setPhoto] = useState("");
  const [tab, setTab] = useState<"gate" | "scan" | "history" | "settings">("gate");
  const [note, setNote] = useState<Note>(null);
  const [busy, setBusy] = useState(false);
  // Thông báo đọc xong, hiện ở mọi tab rồi tự ẩn
  const [done, setDone] = useState("");
  useEffect(() => {
    if (!done) return;
    const timer = setTimeout(() => setDone(""), 8000);
    return () => clearTimeout(timer);
  }, [done]);

  useEffect(() => { restore().then(s => { setServer(s.server); setSignedIn(s.signedIn); }); }, []);

  // undefined: chưa biết; null: biển này không có trong bãi
  const [parked, setParked] = useState<Parked | null>();
  useEffect(() => {
    setParked(undefined);
    if (!signedIn || plate.trim().length < 7) return;
    let stale = false;
    const timer = setTimeout(() => {
      request<Parked[]>(`/parking/sessions?state=open&plate=${encodeURIComponent(plate)}`)
        .then(rows => { if (!stale) setParked(rows[0] ?? null); }, () => {});
    }, 400);
    return () => { stale = true; clearTimeout(timer); };
  }, [plate, signedIn]);

  // số chỗ còn lại; tài khoản không phải admin thì không lấy được, bỏ qua
  const [spaces, setSpaces] = useState("");
  useEffect(() => {
    if (!signedIn || tab !== "gate" || busy) return;
    request<{ capacity: number | null; capacity_note: string }>("/parking/dashboard")
      .then(d => setSpaces(d.capacity ? d.capacity_note : ""), () => setSpaces(""));
  }, [signedIn, tab, busy]);

  const [entry, setEntry] = useState<{ uri?: string; error?: string }>({});
  const entryId = parked?.photos.includes("in") ? parked.id : undefined;
  useEffect(() => {
    setEntry({});
    if (!entryId) return;
    let stale = false;
    downloadImage(`/parking/sessions/${entryId}/photo/in`, `vao-${entryId}.jpg`).then(
      uri => { if (!stale) setEntry({ uri }); },
      (e: Error) => { if (!stale) setEntry({ error: e.message }); });
    return () => { stale = true; };
  }, [entryId]);

  async function run(work: () => Promise<Note>) {
    setBusy(true); setNote(null);
    try { setNote(await work()); }
    catch (e) { setNote({ tone: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  const signIn = () => run(async () => {
    await login(server, email, password);
    setPassword(""); setSignedIn(true);
    return null;
  });

  const signOut = () => run(async () => {
    await logout();
    setSignedIn(false); setPlate(""); setPhoto("");
    return null;
  });

  const takePhoto = () => run(async () => {
    if (!(await ImagePicker.requestCameraPermissionsAsync()).granted) throw new Error("Hãy cho phép app dùng máy ảnh trong Cài đặt.");
    const shot = await ImagePicker.launchCameraAsync({ quality: 0.6 });
    if (shot.canceled) return null;
    const { uri } = shot.assets[0];
    setPhoto(uri); setPlate("");
    const { items } = await request<Read>("/plate/recognize", { method: "POST", body: upload(uri) });
    const best = items.filter(i => i.plate).sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0))[0];
    if (!best) return warn("Không đọc được biển số. Hãy chụp lại hoặc gõ tay.");
    setPlate(best.plate.toUpperCase().replace(/[^A-Z0-9]/g, ""));
    return (best.confidence ?? 0) < 0.6 ? warn("Độ tin cậy thấp, hãy so kỹ biển số.") : ok("So lại biển số rồi bấm Xe vào hoặc Xe ra.");
  });

  const gate = (action: "entry" | "exit") => run(async () => {
    const row = await request<Gate>(`/parking/${action}`, { method: "POST", body: JSON.stringify({ plate }) });
    let done = action === "entry" ? `Xe ${row.plate} đã vào bãi.`
      : row.time_in ? `Xe ${row.plate} đã ra. Phí: ${(row.fee ?? 0).toLocaleString("vi-VN")} đ.`
      : `Xe ${row.plate} không có lượt vào, xử lý trên web.`;
    let failed = "";
    if (photo) {
      const side = action === "entry" ? "in" : "out";
      await request(`/parking/sessions/${row.id}/photo/${side}`, { method: "PUT", body: upload(photo) })
        .catch((e: Error) => { failed = ` Chưa lưu được ảnh: ${e.message}`; });
    }
    setPlate(""); setPhoto("");
    return failed || (action === "exit" && !row.time_in) ? warn(done + failed) : ok(done);
  });

  const banner = busy ? <View style={styles.busy}><ActivityIndicator color={c.blue} /><Text style={styles.noteText}>Đang xử lý…</Text></View>
    : note && <View style={[styles.note, styles[note.tone]]} accessibilityLiveRegion="polite"><Text style={styles.noteText}>{note.text}</Text></View>;

  return <SafeAreaProvider><SafeAreaView style={styles.screen}>
    <StatusBar barStyle="dark-content" />
    <KeyboardAvoidingView style={styles.screen} behavior="padding">
      <View style={styles.header}>
        <Text style={styles.title}>{!signedIn ? "Vision Reader" : tab === "gate" ? "Cổng bãi xe" : tab === "scan" ? "Quét chữ" : tab === "history" ? "Lịch sử" : "Cài đặt"}</Text>
        {signedIn && <Pressable accessibilityRole="button" onPress={signOut} disabled={busy} hitSlop={12}><Text style={styles.link}>Đăng xuất</Text></Pressable>}
      </View>
      {signedIn && <View style={[styles.screen, tab !== "scan" && styles.hidden]}><Scan onDone={setDone} /></View>}
      {signedIn && tab === "history" && <History />}
      {signedIn && tab === "settings" && <Settings />}
      <ScrollView style={signedIn && tab !== "gate" && styles.hidden} contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
        {!signedIn ? <>
          <Text style={styles.hint}>Đăng nhập để dùng cổng bãi xe và quét chữ.</Text>
          <Field label="Địa chỉ máy chủ" placeholder="https://….trycloudflare.com" keyboardType="url" value={server} onChangeText={setServer} />
          <Field label="Email" keyboardType="email-address" value={email} onChangeText={setEmail} />
          <Field label="Mật khẩu" secureTextEntry value={password} onChangeText={setPassword} />
          {banner}
        </> : <>
          <Pressable accessibilityRole="button" accessibilityLabel="Chụp biển số" style={styles.finder} onPress={takePhoto} disabled={busy}>
            {photo ? <Image source={{ uri: photo }} style={StyleSheet.absoluteFill} resizeMode="contain" />
              : <Text style={styles.finderText}>Chạm để chụp biển số</Text>}
            {[styles.tl, styles.tr, styles.bl, styles.br].map((corner, i) => <View key={i} style={[styles.corner, corner]} />)}
          </Pressable>
          {!!photo && <Text style={styles.hint}>Chạm vào ảnh để chụp lại</Text>}
          <TextInput style={[styles.plate, !plate && styles.plateEmpty]} accessibilityLabel="Biển số xe" placeholder="Nhập biển số" placeholderTextColor={c.hint}
            autoCapitalize="characters" autoCorrect={false} maxLength={12} value={plate} onChangeText={t => setPlate(t.toUpperCase())} />
          {!plate && <Text style={styles.hint}>Chụp hoặc gõ biển số để bật nút Xe vào, Xe ra.</Text>}
          {banner}
          {!!spaces && <Text style={styles.hint}>{spaces}</Text>}
          {parked === null && <Text style={styles.hint}>Biển này chưa có trong bãi</Text>}
          {parked && <View style={styles.parked}>
            <Text style={styles.label}>Đang trong bãi, vào lúc {new Date(parked.time_in).toLocaleString("vi-VN")}</Text>
            {parked.photos.includes("in")
              ? entry.uri ? <Image source={{ uri: entry.uri }} style={styles.entryPhoto} resizeMode="contain" accessibilityLabel="Ảnh lúc vào" />
                : <Text style={styles.hint}>{entry.error ? `Không tải được ảnh: ${entry.error}` : "Đang tải ảnh…"}</Text>
              : <Text style={styles.hint}>Không có ảnh lúc vào</Text>}
          </View>}
        </>}
      </ScrollView>
      <View style={[styles.actions, signedIn && tab !== "gate" && styles.hidden]}>
        {!signedIn ? <Button title="Đăng nhập" onPress={signIn} disabled={busy || !server || !email || !password} /> : <>
          <Button title="Xe vào" onPress={() => gate("entry")} disabled={busy || !plate.trim() || !!parked} />
          <Button title="Xe ra" dark onPress={() => gate("exit")} disabled={busy || !plate.trim()} />
        </>}
      </View>
      {signedIn && !!done && <Pressable accessibilityRole="button" accessibilityLiveRegion="polite" style={styles.toast}
        onPress={() => { setTab("scan"); setDone(""); }}>
        <Text style={styles.toastText}>{done} Chạm để xem.</Text>
      </Pressable>}
      {signedIn && <View style={styles.tabs}>
        {([["gate", "Bãi xe"], ["scan", "Quét chữ"], ["history", "Lịch sử"], ["settings", "Cài đặt"]] as const).map(([key, label]) =>
          <Pressable key={key} accessibilityRole="tab" accessibilityState={{ selected: tab === key }} style={[styles.tab, tab === key && styles.tabActive]} onPress={() => setTab(key)}>
            <Text style={[styles.tabText, tab === key && styles.tabOn]}>{label}</Text>
          </Pressable>)}
      </View>}
    </KeyboardAvoidingView>
  </SafeAreaView></SafeAreaProvider>;
}

const corner = { position: "absolute", width: 32, height: 32, borderColor: c.mark } as const;

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: c.paper },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 20, paddingVertical: 16, backgroundColor: c.ink },
  title: { fontSize: 22, fontWeight: "700", color: c.surface },
  link: { fontSize: 15, fontWeight: "600", color: c.mark },
  body: { padding: 20, gap: 16 },
  hidden: { display: "none" },
  toast: { marginHorizontal: 12, marginBottom: 8, padding: 14, borderRadius: 10, backgroundColor: c.ink },
  toastText: { color: c.surface, fontSize: 15, fontWeight: "600" },
  tabs: { flexDirection: "row", backgroundColor: c.surface, borderTopWidth: 1, borderColor: c.line },
  tab: { flex: 1, minHeight: 58, alignItems: "center", justifyContent: "center", borderTopWidth: 4, borderColor: "transparent" },
  tabText: { fontSize: 15, color: c.muted },
  tabOn: { color: c.ink, fontWeight: "700" },
  tabActive: { borderColor: c.mark },
  field: { gap: 6 },
  label: { fontSize: 14, fontWeight: "600", color: c.ink },
  input: { backgroundColor: c.surface, borderWidth: 1, borderColor: c.field, borderRadius: 10, padding: 14, fontSize: 16, color: c.ink },
  finder: { aspectRatio: 4 / 3, backgroundColor: c.surface, alignItems: "center", justifyContent: "center" },
  finderText: { fontSize: 18, fontWeight: "600", color: c.blue },
  corner,
  tl: { top: 0, left: 0, borderTopWidth: 4, borderLeftWidth: 4 },
  tr: { top: 0, right: 0, borderTopWidth: 4, borderRightWidth: 4 },
  bl: { bottom: 0, left: 0, borderBottomWidth: 4, borderLeftWidth: 4 },
  br: { bottom: 0, right: 0, borderBottomWidth: 4, borderRightWidth: 4 },
  hint: { textAlign: "center", color: c.muted },
  plate: { backgroundColor: c.surface, borderWidth: 3, borderColor: c.black, borderRadius: 10, paddingVertical: 10, fontSize: 36, fontWeight: "800", letterSpacing: 2, textAlign: "center", color: c.black },
  plateEmpty: { fontSize: 20, fontWeight: "500", letterSpacing: 0, paddingVertical: 22 },
  parked: { backgroundColor: c.surface, borderRadius: 10, padding: 12, gap: 10 },
  entryPhoto: { aspectRatio: 4 / 3, backgroundColor: c.line, borderRadius: 8 },
  note: { borderRadius: 10, padding: 14 },
  ok: { backgroundColor: "#dcf3e3" },
  warn: { backgroundColor: "#fdf0c8" },
  error: { backgroundColor: "#fbdcda" },
  busy: { flexDirection: "row", gap: 10, padding: 14 },
  noteText: { fontSize: 16, color: c.ink, flexShrink: 1 },
  actions: { flexDirection: "row", gap: 12, paddingHorizontal: 20, paddingVertical: 12 },
  buttonWrap: { flex: 1, borderRadius: 12, overflow: "hidden" },
  button: { minHeight: 60, alignItems: "center", justifyContent: "center", backgroundColor: c.blue },
  dark: { backgroundColor: c.ink },
  off: { backgroundColor: c.line },
  buttonText: { color: c.surface, fontSize: 19, fontWeight: "700" },
  offText: { color: "#5f6a82" },
});
