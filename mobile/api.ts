import { File, Paths } from "expo-file-system";
import * as Store from "expo-secure-store";

let base = "";
let access = "";
type Tokens = { access_token: string; refresh_token: string };

async function send(path: string, init: RequestInit = {}) {
  const headers: Record<string, string> = {};
  if (access) headers.Authorization = `Bearer ${access}`;
  if (typeof init.body === "string") headers["Content-Type"] = "application/json";
  try {
    return await fetch(base + path, { ...init, headers });
  } catch {
    throw new Error("Không kết nối được máy chủ. Kiểm tra backend và địa chỉ tunnel.");
  }
}

async function read<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body: any = await response.json().catch(() => null);
  if (!response.ok || !body) throw new Error(body?.message ?? `Máy chủ trả lỗi ${response.status}`);
  return body as T;
}

async function keep(tokens: Tokens) {
  access = tokens.access_token;
  await Store.setItemAsync("refresh", tokens.refresh_token);
}

async function refresh() {
  const token = await Store.getItemAsync("refresh");
  if (!token) return false;
  const response = await send("/auth/refresh", { method: "POST", body: JSON.stringify({ refresh_token: token }) });
  if (response.status === 401 || response.status === 403) return false;
  await keep(await read<Tokens>(response));
  return true;
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response = await send(path, init);
  if (response.status === 401 && (await refresh())) response = await send(path, init);
  return read<T>(response);
}

/** Ảnh cần đăng nhập: tải về bộ nhớ đệm rồi trả đường dẫn tệp cho <Image>. */
export async function downloadImage(path: string, name: string) {
  let response = await send(path);
  if (response.status === 401 && (await refresh())) response = await send(path);
  if (!response.ok) await read(response);
  const file = new File(Paths.cache, name);
  file.create({ overwrite: true });
  file.write(new Uint8Array(await response.arrayBuffer()));
  return file.uri;
}

export async function login(server: string, email: string, password: string) {
  base = server.trim().replace(/\/+$/, "");
  access = "";
  await keep(await read<Tokens>(await send("/auth/login", { method: "POST", body: JSON.stringify({ email: email.trim(), password }) })));
  await Store.setItemAsync("server", base);
}

/** Mở lại app: dùng phiên đã lưu, trả về địa chỉ máy chủ cũ để điền sẵn. */
export async function restore() {
  base = (await Store.getItemAsync("server")) ?? "";
  return { server: base, signedIn: !!base && (await refresh().catch(() => false)) };
}

export async function logout() {
  await request("/auth/logout", { method: "POST" }).catch(() => {});
  access = "";
  await Store.deleteItemAsync("refresh");
}
