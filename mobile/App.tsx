import { useEffect, useState } from "react";
import { ActivityIndicator, Image, KeyboardAvoidingView, Pressable, ScrollView, StatusBar, StyleSheet, Text, TextInput, type TextInputProps, View } from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import * as ImagePicker from "expo-image-picker";
import { File } from "expo-file-system";
import { login, logout, request, restore } from "./api";

type Gate = { id: number; plate: string; fee: number | null; time_in: string | null };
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
    <TextInput style={styles.input} accessibilityLabel={label} placeholderTextColor="#7b859b" autoCapitalize="none" autoCorrect={false} {...props} />
  </View>;
}

export default function App() {
  const [signedIn, setSignedIn] = useState(false);
  const [server, setServer] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [plate, setPlate] = useState("");
  const [photo, setPhoto] = useState("");
  const [note, setNote] = useState<Note>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { restore().then(s => { setServer(s.server); setSignedIn(s.signedIn); }); }, []);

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

  const banner = busy ? <View style={styles.busy}><ActivityIndicator color="#1d4ed8" /><Text style={styles.noteText}>Đang xử lý…</Text></View>
    : note && <View style={[styles.note, styles[note.tone]]} accessibilityLiveRegion="polite"><Text style={styles.noteText}>{note.text}</Text></View>;

  return <SafeAreaProvider><SafeAreaView style={styles.screen}>
    <StatusBar barStyle="dark-content" />
    <KeyboardAvoidingView style={styles.screen} behavior="padding">
      <View style={styles.header}>
        <Text style={styles.title}>{signedIn ? "Cổng bãi xe" : "Vision Reader"}</Text>
        {signedIn && <Pressable accessibilityRole="button" onPress={signOut} disabled={busy} hitSlop={12}><Text style={styles.link}>Đăng xuất</Text></Pressable>}
      </View>
      <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
        {!signedIn ? <>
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
          <TextInput style={styles.plate} accessibilityLabel="Biển số xe" placeholder="30A12345" placeholderTextColor="#b6bdca"
            autoCapitalize="characters" autoCorrect={false} maxLength={12} value={plate} onChangeText={t => setPlate(t.toUpperCase())} />
          {banner}
        </>}
      </ScrollView>
      <View style={styles.actions}>
        {!signedIn ? <Button title="Đăng nhập" onPress={signIn} disabled={busy || !server || !email || !password} /> : <>
          <Button title="Xe vào" onPress={() => gate("entry")} disabled={busy || !plate.trim()} />
          <Button title="Xe ra" dark onPress={() => gate("exit")} disabled={busy || !plate.trim()} />
        </>}
      </View>
    </KeyboardAvoidingView>
  </SafeAreaView></SafeAreaProvider>;
}

const corner = { position: "absolute", width: 32, height: 32, borderColor: "#f2b400" } as const;

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: "#eef1f4" },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 20, paddingVertical: 14, backgroundColor: "#fff" },
  title: { fontSize: 22, fontWeight: "700", color: "#13203c" },
  link: { fontSize: 15, fontWeight: "600", color: "#1d4ed8" },
  body: { padding: 20, gap: 16 },
  field: { gap: 6 },
  label: { fontSize: 14, fontWeight: "600", color: "#13203c" },
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: "#aab2c2", borderRadius: 10, padding: 14, fontSize: 16, color: "#13203c" },
  finder: { aspectRatio: 4 / 3, backgroundColor: "#fff", alignItems: "center", justifyContent: "center" },
  finderText: { fontSize: 18, fontWeight: "600", color: "#1d4ed8" },
  corner,
  tl: { top: 0, left: 0, borderTopWidth: 4, borderLeftWidth: 4 },
  tr: { top: 0, right: 0, borderTopWidth: 4, borderRightWidth: 4 },
  bl: { bottom: 0, left: 0, borderBottomWidth: 4, borderLeftWidth: 4 },
  br: { bottom: 0, right: 0, borderBottomWidth: 4, borderRightWidth: 4 },
  hint: { textAlign: "center", color: "#56617a" },
  plate: { backgroundColor: "#fff", borderWidth: 3, borderColor: "#111827", borderRadius: 10, paddingVertical: 10, fontSize: 36, fontWeight: "800", letterSpacing: 2, textAlign: "center", color: "#111827" },
  note: { borderRadius: 10, padding: 14 },
  ok: { backgroundColor: "#dcf3e3" },
  warn: { backgroundColor: "#fdf0c8" },
  error: { backgroundColor: "#fbdcda" },
  busy: { flexDirection: "row", gap: 10, padding: 14 },
  noteText: { fontSize: 16, color: "#13203c", flexShrink: 1 },
  actions: { flexDirection: "row", gap: 12, paddingHorizontal: 20, paddingVertical: 12 },
  buttonWrap: { flex: 1, borderRadius: 12, overflow: "hidden" },
  button: { minHeight: 60, alignItems: "center", justifyContent: "center", backgroundColor: "#1d4ed8" },
  dark: { backgroundColor: "#13203c" },
  off: { backgroundColor: "#d5dae2" },
  buttonText: { color: "#fff", fontSize: 19, fontWeight: "700" },
  offText: { color: "#5f6a82" },
});
