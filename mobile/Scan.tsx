import { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, Share, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import { request, uploadFile } from "./api";

const TYPES = { ocr: "Chữ in", ocr_en: "Chữ in tiếng Anh", hand: "Chữ viết tay (thử nghiệm)", digit: "Chữ số viết tay" };
type Type = keyof typeof TYPES;
type Result = { id: number; page: number; content: string; low_confidence: boolean; corrected_content: string | null };
type Job = { id: number; type: string; status: string; error_message: string | null; note: string | null; results: Result[] };
type Item = { id: number; file_name: string; type: string; status: string; preview: string; created_at: string };
type Output = { key: string; name: string; text: string; unsure: boolean; jobId?: number };

const DOCS = { invoice: "Hóa đơn", receipt: "Phiếu thu", vehicle_registration: "Đăng ký xe", cccd: "Căn cước" };
type Doc = keyof typeof DOCS;
type Extracted = { fields: Record<string, string | null>; found_fields: number; total_fields: number };
const FIELDS: Record<string, string> = {
  invoice_number: "Số hóa đơn", receipt_number: "Số phiếu", issue_date: "Ngày lập", tax_code: "Mã số thuế",
  seller: "Đơn vị bán", total_amount: "Tổng tiền", vat: "Thuế GTGT", payer: "Người nộp", reason: "Lý do nộp",
  amount: "Số tiền", plate: "Biển số", owner: "Chủ xe", chassis_number: "Số khung", engine_number: "Số máy",
  brand: "Nhãn hiệu", id_number: "Số căn cước", full_name: "Họ tên", birth_date: "Ngày sinh",
  gender: "Giới tính", hometown: "Quê quán", residence: "Nơi thường trú",
};

const output = (job: Job, name: string): Output => ({
  key: `${job.id}`, name,
  text: job.status === "done"
    ? job.results.map(r => r.corrected_content ?? r.content).join("\n") || "Không đọc được chữ nào."
    : job.error_message ?? "Công việc chưa xong, hãy xem lại trong Lịch sử.",
  jobId: job.status === "done" && job.type !== "digit" && job.results.length ? job.id : undefined,
  unsure: job.results.some(r => r.low_confidence && r.corrected_content === null),
});

function Chip({ title, onPress, on }: { title: string; onPress: () => void; on?: boolean }) {
  return <Pressable accessibilityRole="button" accessibilityState={{ selected: on }} style={[s.chip, on && s.chipOn]} onPress={onPress}>
    <Text style={[s.chipText, on && s.chipTextOn]}>{title}</Text>
  </Pressable>;
}

function Extract({ jobId }: { jobId: number }) {
  const [doc, setDoc] = useState<Doc>();
  const [data, setData] = useState<Extracted>();
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);

  async function run(next: Doc) {
    if (busy) return;
    setBusy(true); setDoc(next); setData(undefined); setStatus("Đang trích xuất…");
    try {
      setData(await request<Extracted>("/ocr/extract", { method: "POST", body: JSON.stringify({ job_id: jobId, doc_type: next }) }));
      setStatus("");
    } catch (e) { setStatus((e as Error).message); }
    finally { setBusy(false); }
  }

  const lines = data ? Object.entries(data.fields).map(([key, value]) => `${FIELDS[key] ?? key}: ${value ?? "(không tìm thấy)"}`) : [];
  return <>
    <Text style={s.small}>Trích xuất thông tin theo loại giấy tờ</Text>
    <View style={s.chips}>{(Object.keys(DOCS) as Doc[]).map(key => <Chip key={key} title={DOCS[key]} on={doc === key} onPress={() => run(key)} />)}</View>
    {!!status && <Text style={s.text}>{status}</Text>}
    {data && <>
      <Text style={s.small}>Tìm được {data.found_fields}/{data.total_fields} trường</Text>
      <Text style={s.text} selectable>{lines.join("\n")}</Text>
      <Text style={s.warn}>Kết quả chỉ là gợi ý, hãy so lại với giấy tờ.</Text>
      <Chip title="Chia sẻ thông tin" onPress={() => Share.share({ message: lines.join("\n") })} />
    </>}
  </>;
}

function Card({ item }: { item: Output }) {
  return <View style={s.card}>
    <Text style={s.small}>{item.name}</Text>
    <Text style={s.text} selectable>{item.text}</Text>
    {item.unsure && <Text style={s.warn}>Có chỗ đọc chưa chắc, hãy so lại với ảnh.</Text>}
    <Chip title="Chia sẻ hoặc sao chép" onPress={() => Share.share({ message: item.text })} />
    {item.jobId !== undefined && <Extract jobId={item.jobId} />}
  </View>;
}

export function Scan() {
  const [type, setType] = useState<Type>("ocr");
  const [outputs, setOutputs] = useState<Output[]>([]);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  async function read(files: { uri: string; name: string }[]) {
    setOutputs([]);
    for (const [index, file] of files.entries()) {
      setStatus(`Đang đọc tệp ${index + 1}/${files.length}…`);
      try {
        const { id } = await uploadFile(file.uri);
        let job = await request<Job>("/jobs", { method: "POST", body: JSON.stringify({ file_id: id, type }) });
        for (let i = 0; i < 120 && alive.current && (job.status === "pending" || job.status === "processing"); i++) {
          await new Promise(done => setTimeout(done, 1500));
          job = await request<Job>(`/jobs/${job.id}`);
        }
        if (!alive.current) return;
        setOutputs(list => [...list, output(job, file.name)]);
      } catch (e) {
        setOutputs(list => [...list, { key: `loi-${index}`, name: file.name, text: (e as Error).message, unsure: false }]);
      }
    }
  }

  async function pick(source: "camera" | "gallery" | "pdf") {
    setBusy(true); setStatus("");
    try {
      let files: { uri: string; name: string }[] = [];
      if (source === "pdf") {
        const picked = await DocumentPicker.getDocumentAsync({ type: "application/pdf" });
        if (!picked.canceled) files = picked.assets.map(a => ({ uri: a.uri, name: a.name }));
      } else {
        if (source === "camera" && !(await ImagePicker.requestCameraPermissionsAsync()).granted) throw new Error("Hãy cho phép app dùng máy ảnh trong Cài đặt.");
        // quality: 1 để không nén thêm, nén làm chữ mờ
        const picked = source === "camera"
          ? await ImagePicker.launchCameraAsync({ quality: 1, allowsEditing: true })
          : await ImagePicker.launchImageLibraryAsync({ quality: 1, allowsMultipleSelection: true, selectionLimit: 10 });
        if (!picked.canceled) files = picked.assets.map((a, i) => ({ uri: a.uri, name: a.fileName ?? `anh-${i + 1}.jpg` }));
      }
      if (files.length) await read(files);
      setStatus("");
    } catch (e) { setStatus((e as Error).message); }
    finally { setBusy(false); }
  }

  return <ScrollView contentContainerStyle={s.body}>
    <View style={s.chips}>{(Object.keys(TYPES) as Type[]).map(key => <Chip key={key} title={TYPES[key]} on={type === key} onPress={() => !busy && setType(key)} />)}</View>
    <View style={s.chips}>
      <Chip title="Chụp ảnh" onPress={() => !busy && pick("camera")} />
      <Chip title="Chọn ảnh" onPress={() => !busy && pick("gallery")} />
      {(type === "ocr" || type === "ocr_en") && <Chip title="Chọn PDF" onPress={() => !busy && pick("pdf")} />}
    </View>
    {busy && <ActivityIndicator color="#1d4ed8" />}
    {!!status && <Text style={s.text}>{status}</Text>}
    {outputs.map(item => <Card key={item.key} item={item} />)}
  </ScrollView>;
}

export function History() {
  const [items, setItems] = useState<Item[]>([]);
  const [open, setOpen] = useState<Output>();
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState("Đang tải…");

  useEffect(() => {
    request<{ items: Item[]; total: number }>(`/results?page=${page}`).then(data => {
      setItems(list => page === 1 ? data.items : [...list, ...data.items]);
      setTotal(data.total); setStatus(data.total ? "" : "Chưa có lần nhận dạng nào.");
    }, (e: Error) => setStatus(e.message));
  }, [page]);

  const show = (item: Item) => request<Job>(`/jobs/${item.id}`)
    .then(job => setOpen(output(job, item.file_name)), (e: Error) => setStatus(e.message));

  return <ScrollView contentContainerStyle={s.body}>
    {!!status && <Text style={s.text}>{status}</Text>}
    {open ? <><Chip title="Quay lại danh sách" onPress={() => setOpen(undefined)} /><Card key={open.key} item={open} /></> : <>
      {items.map(item => <Pressable key={item.id} accessibilityRole="button" style={s.card} onPress={() => show(item)}>
        <Text style={s.text} numberOfLines={2}>{item.preview || item.file_name}</Text>
        <Text style={s.small}>{new Date(item.created_at).toLocaleString("vi-VN")}</Text>
      </Pressable>)}
      {items.length < total && <Chip title="Xem thêm" onPress={() => setPage(page + 1)} />}
    </>}
  </ScrollView>;
}

const s = StyleSheet.create({
  body: { padding: 20, gap: 14 },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { alignSelf: "flex-start", minHeight: 48, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: "#1d4ed8", backgroundColor: "#fff" },
  chipOn: { backgroundColor: "#1d4ed8" },
  chipText: { fontSize: 15, fontWeight: "600", color: "#1d4ed8" },
  chipTextOn: { color: "#fff" },
  card: { backgroundColor: "#fff", borderRadius: 10, padding: 14, gap: 8 },
  text: { fontSize: 16, lineHeight: 24, color: "#13203c" },
  small: { fontSize: 13, color: "#56617a" },
  warn: { fontSize: 14, color: "#7a5200" },
});
