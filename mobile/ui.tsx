import { Pressable, StyleSheet, Text, View } from "react-native";
import { c } from "./theme";

export function Segmented<K extends string>({ options, value, onChange, grid }: { options: readonly (readonly [K, string])[]; value: K; onChange: (key: K) => void; grid?: boolean }) {
  return <View style={[s.track, grid && s.grid]}>
    {options.map(([key, label]) => <Pressable key={key} accessibilityRole="button" accessibilityState={{ selected: key === value }}
      style={[s.item, grid && s.half, key === value && s.on]} onPress={() => onChange(key)}>
      <Text style={[s.itemText, key === value && s.onText]}>{label}</Text>
    </Pressable>)}
  </View>;
}

export function CaptureBox({ title, hint, onPress }: { title: string; hint: string; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={title} style={s.box} onPress={onPress}>
    <Text style={s.boxTitle}>{title}</Text>
    <Text style={s.hint}>{hint}</Text>
    {[s.tl, s.tr, s.bl, s.br].map((corner, i) => <View key={i} style={[s.corner, corner]} />)}
  </Pressable>;
}

export function Btn({ title, onPress }: { title: string; onPress: () => void }) {
  return <Pressable accessibilityRole="button" style={s.btn} onPress={onPress}><Text style={s.btnText}>{title}</Text></Pressable>;
}

const s = StyleSheet.create({
  track: { flexDirection: "row", gap: 4, padding: 4, borderRadius: 12, backgroundColor: c.line },
  grid: { flexWrap: "wrap" },
  item: { flex: 1, minHeight: 44, alignItems: "center", justifyContent: "center", paddingHorizontal: 6, borderRadius: 8 },
  half: { flexGrow: 1, flexShrink: 0, flexBasis: "45%" },
  on: { backgroundColor: c.surface },
  itemText: { fontSize: 14, textAlign: "center", color: c.muted },
  onText: { color: c.ink, fontWeight: "700" },
  box: { minHeight: 180, alignItems: "center", justifyContent: "center", gap: 6, padding: 20, backgroundColor: c.surface },
  boxTitle: { fontSize: 18, fontWeight: "600", color: c.blue },
  hint: { fontSize: 14, textAlign: "center", color: c.muted },
  corner: { position: "absolute", width: 28, height: 28, borderColor: c.mark },
  tl: { top: 0, left: 0, borderTopWidth: 4, borderLeftWidth: 4 },
  tr: { top: 0, right: 0, borderTopWidth: 4, borderRightWidth: 4 },
  bl: { bottom: 0, left: 0, borderBottomWidth: 4, borderLeftWidth: 4 },
  br: { bottom: 0, right: 0, borderBottomWidth: 4, borderRightWidth: 4 },
  btn: { flex: 1, minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: 10, borderWidth: 1, borderColor: c.blue, backgroundColor: c.surface },
  btnText: { fontSize: 15, fontWeight: "600", color: c.blue },
});
