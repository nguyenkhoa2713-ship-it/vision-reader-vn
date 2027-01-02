import { useEffect, useRef, useState } from "react";
import { Btn, CaptureBox, Segmented, State as Notice } from "./ui";
import { c } from "./theme";
import { ActivityIndicator, Pressable, ScrollView, Share, Platform, StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import * as Sharing from "expo-sharing";
import { Reader } from "./Reader";
import { Ask } from "./Ask";
import { Table } from "./Table";
import { Seal } from "./Seal";
import { Signature } from "./Signature";
import { downloadImage, request, uploadFile } from "./api";

const TYPES = { ocr: "Chữ in", ocr_en: "Chữ in tiếng Anh", hand: "Chữ viết tay (thử nghiệm)", digit: "Chữ số viết tay" };
type Type = keyof typeof TYPES;
type Result = { id: number; page: number; content: string; low_confidence: boolean; corrected_content: string | null };
type Job = { id: number; type: string; status: string; error_message: string | null; note: string | null; results: Result[] };
type Item = { id: number; file_name: string; type: string; status: string; preview: string; created_at: string };
type Output = { key: string; name: string; text: string; unsure: boolean; jobId?: number; done?: { id: number; results: Result[] } };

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
  done: job.status === "done" && job.results.length ? { id: job.id, results: job.results } : undefined,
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

const TOOLS = { ask: "Hỏi và dịch", extract: "Trích thông tin", image: "Bảng, dấu, chữ ký" };
type Tool = keyof typeof TOOLS;

const current = (r: Result) => r.corrected_content ?? r.content;

function Card({ item }: { item: Output }) {
  const [results, setResults] = useState(item.done?.results ?? []);
  const [draft, setDraft] = useState<string[]>();
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const [tool, setTool] = useState<Tool>();
  const [full, setFull] = useState(false);
  const [exporting, setExporting] = useState(false);
  const text = item.done ? results.map(current).join("\n") : item.text;
  const unsure = item.done ? results.some(r => r.low_confidence && r.corrected_content === null) : item.unsure;

  async function run(work: () => Promise<string>) {
    if (busy) return;
    setBusy(true); setStatus("Đang xử lý…");
    try { setStatus(await work()); }
    catch (e) { setStatus((e as Error).message); }
    finally { setBusy(false); }
  }

  const save = () => run(async () => {
    if (!draft) return "";
    if (draft.some(t => !t.trim())) throw new Error("Không được để trống nội dung.");
    const next = [...results];
    for (const [i, r] of results.entries()) {
      if (draft[i] === current(r)) continue;
      await request(`/results/${r.id}/corrections`, { method: "POST", body: JSON.stringify({ content: draft[i] }) });
      next[i] = { ...r, corrected_content: draft[i] };
      setResults([...next]);
    }
    setDraft(undefined);
    return "Đã lưu bản sửa.";
  });

  const save_as = (format: "docx" | "xlsx") => run(async () => {
    const name = `ket-qua-${item.done!.id}.${format}`;
    const uri = await downloadImage(`/jobs/${item.done!.id}/export?format=${format}`, name);
    if (Platform.OS === "web") {
      const link = document.createElement("a");
      link.href = uri; link.download = name; link.click();
    } else await Sharing.shareAsync(uri);
    return "Đã tạo tệp.";
  });

  return <View style={s.card}>
    <Text style={s.small}>{item.name}</Text>
    {draft ? draft.map((value, i) => <TextInput key={results[i].id} style={[s.text, s.input]} multiline value={value}
        accessibilityLabel={`Nội dung phần ${i + 1}`} onChangeText={t => setDraft(draft.map((old, j) => j === i ? t : old))} />)
      : <Text style={s.text} selectable numberOfLines={full ? undefined : 12}>{text}</Text>}
    {!draft && text.split("\n").length > 12 && <Pressable accessibilityRole="button" style={s.more} onPress={() => setFull(!full)}>
      <Text style={s.moreText}>{full ? "Thu gọn" : "Xem hết văn bản"}</Text>
    </Pressable>}
    {unsure && <Text style={s.warn}>Có chỗ đọc chưa chắc, hãy so lại với ảnh.</Text>}
    <View style={s.chips}>
      {draft ? <><Chip title="Lưu" on onPress={save} /><Chip title="Hủy" onPress={() => !busy && setDraft(undefined)} /></> : <>
        {item.done && <Chip title="Sửa" onPress={() => { setStatus(""); setDraft(results.map(current)); }} />}
        <Chip title="Chia sẻ hoặc sao chép" onPress={() => Share.share({ message: text })} />
        {item.done && <Chip title="Xuất tệp" on={exporting} onPress={() => setExporting(!exporting)} />}
      </>}
    </View>
    {exporting && !draft && item.done && <View style={s.chips}>
      <Chip title="Word (.docx)" onPress={() => save_as("docx")} />
      <Chip title="Excel (.xlsx)" onPress={() => save_as("xlsx")} />
    </View>}
    {!!status && <Text style={s.small}>{status}</Text>}
    {!draft && !!text && <Reader key={`doc-${text}`} text={text} />}
    {/* Ẩn bằng style chứ không gỡ, để đổi nhóm không mất kết quả đã chạy */}
    {!draft && item.jobId !== undefined && <>
      <View style={s.chips}>{(Object.keys(TOOLS) as Tool[]).map(key =>
        <Chip key={key} title={TOOLS[key]} on={tool === key} onPress={() => setTool(tool === key ? undefined : key)} />)}</View>
      <View style={[s.panel, tool !== "ask" && s.hidden]}><Ask key={`ask-${text}`} jobId={item.jobId} /></View>
      <View style={[s.panel, tool !== "extract" && s.hidden]}><Extract key={text} jobId={item.jobId} /></View>
      <View style={[s.panel, tool !== "image" && s.hidden]}>
        <Table key={`table-${item.jobId}`} jobId={item.jobId} />
        <Seal key={`seal-${item.jobId}`} jobId={item.jobId} />
        <Signature key={`signature-${item.jobId}`} jobId={item.jobId} />
      </View>
    </>}
  </View>;
}

export function Scan({ onDone }: { onDone?: (message: string) => void }) {
  const [type, setType] = useState<Type>("ocr");
  const [outputs, setOutputs] = useState<Output[]>([]);
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  async function read(files: { uri: string; name: string }[]) {
    setOutputs([]);
    let failed = 0;
    for (const [index, file] of files.entries()) {
      setStatus(`Đang đọc tệp ${index + 1}/${files.length}…`);
      try {
        const { id } = await uploadFile(file.uri);
        let job = await request<Job>("/jobs", { method: "POST", body: JSON.stringify({ file_id: id, type }) });
        // Máy chủ cho mỗi việc chạy tối đa 5 phút nên hỏi tới 5 phút rưỡi.
        // Rớt mạng thoáng qua thì hỏi lại, vì việc vẫn đang chạy trên máy chủ.
        for (let i = 0, lost = 0; i < 220 && alive.current && (job.status === "pending" || job.status === "processing"); i++) {
          await new Promise(done => setTimeout(done, 1500));
          try { job = await request<Job>(`/jobs/${job.id}`); lost = 0; }
          catch (e) { if (++lost >= 5) throw e; }
        }
        if (!alive.current) return;
        if (job.status !== "done") failed++;
        setOutputs(list => [...list, output(job, file.name)]);
      } catch (e) {
        failed++;
        setOutputs(list => [...list, { key: `loi-${index}`, name: file.name, text: (e as Error).message, unsure: false }]);
      }
    }
    if (alive.current) onDone?.(failed ? `Đọc xong ${files.length - failed}/${files.length} tệp, ${failed} tệp chưa được.` : `Đã đọc xong ${files.length} tệp.`);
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
    <Segmented grid options={Object.entries(TYPES) as [Type, string][]} value={type} onChange={key => !busy && setType(key)} />
    <CaptureBox compact={!!outputs.length} title="Chụp ảnh để đọc chữ" hint="Đặt giấy phẳng, đủ sáng" onPress={() => !busy && pick("camera")} />
    <View style={s.chips}>
      <Btn title="Chọn ảnh" onPress={() => !busy && pick("gallery")} />
      {(type === "ocr" || type === "ocr_en") && <Btn title="Chọn PDF" onPress={() => !busy && pick("pdf")} />}
    </View>
    {busy && <ActivityIndicator color={c.blue} />}
    {!!status && <Text style={s.text}>{status}</Text>}
    {outputs.map(item => <Card key={item.key} item={item} />)}
  </ScrollView>;
}

const KIND_FILTER = [["", "Tất cả"], ["ocr", "Chữ in"], ["ocr_en", "In tiếng Anh"], ["hand", "Viết tay"], ["digit", "Chữ số"], ["plate", "Biển số"]] as const;
const STATUS_FILTER = [["", "Tất cả"], ["done", "Xong"], ["failed", "Lỗi"], ["pending", "Đang chờ"], ["processing", "Đang xử lý"], ["cancelled", "Đã hủy"]] as const;
const RANGES = [["", "Tất cả"], ["0", "Hôm nay"], ["6", "7 ngày"], ["29", "30 ngày"]] as const;
type Filter = { q: string; type: (typeof KIND_FILTER)[number][0]; status: (typeof STATUS_FILTER)[number][0]; range: (typeof RANGES)[number][0] };
const NO_FILTER: Filter = { q: "", type: "", status: "", range: "" };

// Tự ghép chuỗi truy vấn; range là số ngày lùi lại tính từ hôm nay, theo giờ Việt Nam
const historyPath = (filter: Filter, page: number) => {
  const from = filter.range && new Date(Date.now() + 7 * 3600e3 - Number(filter.range) * 86400e3).toISOString().slice(0, 10);
  return "/results?" + Object.entries({ page: String(page), q: filter.q, type: filter.type, status: filter.status, date_from: from })
    .filter(([, value]) => value).map(([key, value]) => `${key}=${encodeURIComponent(value)}`).join("&");
};

// Xóa phải xác nhận, vì mất cả kết quả lẫn bản đã sửa
function Remove({ jobId, onDone }: { jobId: number; onDone: () => void }) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    if (busy) return;
    setBusy(true); setError("");
    try { await request(`/results/${jobId}`, { method: "DELETE" }); onDone(); }
    catch (e) { setError((e as Error).message); setBusy(false); }
  }

  const button = (title: string, onPress: () => void, danger?: boolean) =>
    <Pressable accessibilityRole="button" accessibilityState={{ disabled: busy }} disabled={busy} style={[s.chip, danger && s.danger]} onPress={onPress}>
      <Text style={[s.chipText, danger && s.dangerText]}>{title}</Text>
    </Pressable>;

  return <View style={s.panel}>
    {asking && <Text style={s.warn}>Xóa hẳn mục này và các bản đã sửa? Không lấy lại được.</Text>}
    <View style={s.chips}>
      {asking ? <>{button(busy ? "Đang xóa…" : "Xóa hẳn", remove, true)}{button("Giữ lại", () => { setAsking(false); setError(""); })}</>
        : button("Xóa kết quả này", () => setAsking(true), true)}
    </View>
    {!!error && <Text style={s.warn}>{error}</Text>}
  </View>;
}

export function History() {
  const [items, setItems] = useState<Item[]>([]);
  const [open, setOpen] = useState<Output>();
  // Đổi bộ lọc thì về trang 1 trong cùng một lần cập nhật
  const [{ filter, page }, setQuery] = useState({ filter: NO_FILTER, page: 1 });
  const [search, setSearch] = useState("");
  const [showFilters, setShowFilters] = useState(false);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState("");
  const [failed, setFailed] = useState(false); // lỗi tải danh sách thì cho thử lại
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let stale = false;
    setLoading(true); setStatus(""); setFailed(false);
    if (page === 1) setItems([]);
    request<{ items: Item[]; total: number }>(historyPath(filter, page)).then(data => {
      if (stale) return;
      setItems(list => page === 1 ? data.items : [...list, ...data.items]);
      setTotal(data.total);
      const filtered = Object.values(filter).some(Boolean);
      setStatus(data.total ? "" : filtered ? "Không có mục nào khớp bộ lọc." : "Chưa có lần nhận dạng nào. Vào tab Quét chữ để bắt đầu.");
      setLoading(false);
    }, (e: Error) => { if (!stale) { setStatus(e.message); setFailed(true); setLoading(false); } });
    return () => { stale = true; };
  }, [filter, page, attempt]);

  const apply = (change: Partial<Filter>) => setQuery({ filter: { ...filter, q: search.trim(), ...change }, page: 1 });
  const clear = () => { setSearch(""); setQuery({ filter: NO_FILTER, page: 1 }); };
  const extra = [filter.type, filter.status, filter.range].filter(Boolean).length;

  const show = (item: Item) => {
    setStatus("Đang mở…"); setFailed(false);
    request<Job>(`/jobs/${item.id}`)
      .then(job => { setStatus(""); setOpen(output(job, item.file_name)); }, (e: Error) => setStatus(e.message));
  };

  // Xóa xong thì tải lại từ trang 1, để "Xem thêm" không bỏ sót mục
  const removed = () => {
    setOpen(undefined);
    setQuery({ filter, page: 1 });
    setAttempt(n => n + 1);
  };

  return <ScrollView contentContainerStyle={s.body} keyboardShouldPersistTaps="handled">
    {!open && <>
      <TextInput style={s.search} value={search} onChangeText={setSearch} maxLength={100} returnKeyType="search" onSubmitEditing={() => apply({})}
        accessibilityLabel="Tìm trong lịch sử" placeholder="Tên tệp, nội dung" placeholderTextColor={c.hint} />
      <View style={s.chips}>
        <Chip title="Tìm" on onPress={() => apply({})} />
        <Chip title={showFilters ? "Ẩn bộ lọc" : extra ? `Bộ lọc (${extra})` : "Bộ lọc"} onPress={() => setShowFilters(!showFilters)} />
        {(!!filter.q || extra > 0) && <Chip title="Xóa bộ lọc" onPress={clear} />}
      </View>
      {showFilters && <View style={s.panel}>
        <Text style={s.small}>Loại</Text>
        <Segmented grid options={KIND_FILTER} value={filter.type} onChange={type => apply({ type })} />
        <Text style={s.small}>Trạng thái</Text>
        <Segmented grid options={STATUS_FILTER} value={filter.status} onChange={status => apply({ status })} />
        <Text style={s.small}>Thời gian</Text>
        <Segmented options={RANGES} value={filter.range} onChange={range => apply({ range })} />
      </View>}
    </>}
    {!open && <Notice loading={loading} text={status} onRetry={failed ? () => setAttempt(attempt + 1) : undefined} />}
    {open ? <><Chip title="Quay lại danh sách" onPress={() => setOpen(undefined)} /><Card key={open.key} item={open} />
      <Remove key={`xoa-${open.key}`} jobId={Number(open.key)} onDone={removed} /></> : <>
      {items.map(item => <Pressable key={item.id} accessibilityRole="button" style={s.card} onPress={() => show(item)}>
        <Text style={s.text} numberOfLines={2}>{item.preview || item.file_name}</Text>
        <Text style={s.small}>{new Date(item.created_at).toLocaleString("vi-VN")}</Text>
      </Pressable>)}
      {!loading && !failed && items.length < total && <Chip title="Xem thêm" onPress={() => setQuery({ filter, page: page + 1 })} />}
    </>}
  </ScrollView>;
}

const s = StyleSheet.create({
  body: { padding: 20, gap: 14 },
  panel: { gap: 8 },
  hidden: { display: "none" },
  more: { minHeight: 44, justifyContent: "center" },
  moreText: { fontSize: 14, fontWeight: "600", color: c.blue },
  danger: { borderColor: "#8f1d14", backgroundColor: "#fbdcda" },
  dangerText: { color: "#8f1d14" },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { alignSelf: "flex-start", minHeight: 48, justifyContent: "center", paddingHorizontal: 16, borderRadius: 10, borderWidth: 1, borderColor: c.blue, backgroundColor: c.surface },
  chipOn: { backgroundColor: c.blue },
  chipText: { fontSize: 15, fontWeight: "600", color: c.blue },
  chipTextOn: { color: c.surface },
  card: { backgroundColor: c.surface, borderRadius: 10, padding: 14, gap: 8 },
  text: { fontSize: 16, lineHeight: 24, color: c.ink },
  small: { fontSize: 13, color: c.muted },
  warn: { fontSize: 14, color: c.warnText },
  search: { backgroundColor: c.surface, borderWidth: 1, borderColor: c.field, borderRadius: 10, padding: 14, fontSize: 16, color: c.ink },
  input: { borderWidth: 1, borderColor: c.field, borderRadius: 10, padding: 10, minHeight: 240, textAlignVertical: "top" },
});
