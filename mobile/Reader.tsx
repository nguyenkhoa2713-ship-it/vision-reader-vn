import { useEffect, useRef, useState } from "react";
import { c } from "./theme";
import { Pressable, StyleSheet, Text, View } from "react-native";
import * as Speech from "expo-speech";

const KINDS: [string, [RegExp, number][]][] = [
  ["Hóa đơn", [[/HOA DON/, 3], [/TONG CONG/, 2], [/THANH TOAN/, 1], [/TAM TINH/, 1], [/THUE (GTGT|VAT)/, 2]]],
  ["Phiếu thu", [[/PHIEU THU/, 5], [/NGUOI NOP/, 2], [/LY DO NOP/, 2]]],
  ["Đăng ký xe", [[/DANG KY (XE|MO TO|O TO)/, 5], [/SO MAY/, 2], [/SO KHUNG/, 2]]],
  ["Căn cước", [[/CAN CUOC/, 5], [/CONG DAN/, 2], [/QUOC TICH/, 1]]],
];

// Đoán theo từ khóa, không phân biệt dấu; dưới 3 điểm thì coi là chưa rõ
export function classify(text: string) {
  const plain = text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "D").toUpperCase();
  let best = "Chưa rõ", top = 2;
  for (const [name, rules] of KINDS) {
    let score = rules.reduce((sum, [rule, point]) => sum + (rule.test(plain) ? point : 0), 0);
    // "VAT" xét trên chữ gốc, vì bỏ dấu thì "vật" cũng thành "VAT"
    if (name === "Hóa đơn" && !/THUE (GTGT|VAT)/.test(plain) && /(^|[^\p{L}])VAT($|[^\p{L}])/u.test(text.normalize("NFC"))) score += 2;
    if (score > top) { best = name; top = score; }
  }
  return best;
}

// Có chữ riêng của tiếng Việt thì đọc giọng Việt, kể cả khi lẫn vài từ tiếng Anh
export function voiceOf(text: string) {
  const vietnamese = /[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/i.test(text.normalize("NFC"));
  return !vietnamese && /\b(the|and|of)\b/i.test(text) ? "en-US" : "vi-VN";
}

// Cả app chỉ có một giọng đọc: nhớ thẻ đang đọc để trả nút của nó về "Đọc thành tiếng"
let stopCurrent: (() => void) | undefined;

export function Reader({ text }: { text: string }) {
  const [speaking, setSpeaking] = useState(false);
  const mine = useRef<() => void>(undefined);
  // Chỉ dừng giọng đọc khi chính thẻ này đang đọc
  useEffect(() => () => { if (mine.current && stopCurrent === mine.current) { stopCurrent = undefined; Speech.stop(); } }, []);

  const toggle = () => {
    stopCurrent?.();
    stopCurrent = undefined;
    Speech.stop();
    if (speaking) return;
    const lines = text.split("\n").filter(line => /[\p{L}\p{N}]/u.test(line));
    if (!lines.length) return;
    const language = voiceOf(text);
    const reset = () => setSpeaking(false);
    mine.current = stopCurrent = reset;
    setSpeaking(true);
    // Bỏ qua sự kiện đến muộn của lượt đọc cũ
    const end = () => { if (stopCurrent === reset) { stopCurrent = undefined; reset(); } };
    lines.forEach((line, i) => Speech.speak(line, {
      language,
      onDone: i === lines.length - 1 ? end : undefined,
      onError: end,
    }));
  };

  return <View style={s.box}>
    <Text style={s.kind}>Loại tài liệu (đoán): {classify(text)}</Text>
    <Pressable accessibilityRole="button" style={s.button} onPress={toggle}>
      <Text style={s.label}>{speaking ? "Dừng đọc" : "Đọc thành tiếng"}</Text>
    </Pressable>
  </View>;
}

const s = StyleSheet.create({
  box: { gap: 8, alignItems: "flex-start" },
  kind: { fontSize: 14, color: c.ink },
  button: { minHeight: 44, justifyContent: "center", paddingHorizontal: 14, borderRadius: 10, borderWidth: 1, borderColor: c.blue },
  label: { fontSize: 14, fontWeight: "600", color: c.blue },
});
