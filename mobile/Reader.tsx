import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import * as Speech from "expo-speech";

const KINDS: [string, [RegExp, number][]][] = [
  ["Hóa đơn", [[/HOA DON/, 3], [/TONG CONG/, 2], [/THANH TOAN/, 1], [/TAM TINH/, 1], [/\bVAT\b|THUE GTGT/, 2]]],
  ["Phiếu thu", [[/PHIEU THU/, 5], [/NGUOI NOP/, 2], [/LY DO NOP/, 2]]],
  ["Đăng ký xe", [[/DANG KY (XE|MO TO|O TO)/, 5], [/SO MAY/, 2], [/SO KHUNG/, 2]]],
  ["Căn cước", [[/CAN CUOC/, 5], [/CONG DAN/, 2], [/QUOC TICH/, 1]]],
];

// Đoán theo từ khóa, không phân biệt dấu; dưới 2 điểm thì coi là chưa rõ
export function classify(text: string) {
  const plain = text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "D").toUpperCase();
  let best = "Chưa rõ", top = 1;
  for (const [name, rules] of KINDS) {
    const score = rules.reduce((sum, [rule, point]) => sum + (rule.test(plain) ? point : 0), 0);
    if (score > top) { best = name; top = score; }
  }
  return best;
}

export function Reader({ text }: { text: string }) {
  const [speaking, setSpeaking] = useState(false);
  useEffect(() => () => { Speech.stop(); }, []);

  const toggle = () => {
    Speech.stop();
    if (speaking) return setSpeaking(false);
    const lines = text.split("\n").filter(line => /[\p{L}\p{N}]/u.test(line));
    if (!lines.length) return;
    const language = /\b(the|and|of)\b/i.test(text) ? "en-US" : "vi-VN";
    setSpeaking(true);
    lines.forEach((line, i) => Speech.speak(line, {
      language,
      onDone: i === lines.length - 1 ? () => setSpeaking(false) : undefined,
      onError: () => setSpeaking(false),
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
  kind: { fontSize: 14, color: "#13203c" },
  button: { minHeight: 44, justifyContent: "center", paddingHorizontal: 14, borderRadius: 10, borderWidth: 1, borderColor: "#1d4ed8" },
  label: { fontSize: 14, fontWeight: "600", color: "#1d4ed8" },
});
