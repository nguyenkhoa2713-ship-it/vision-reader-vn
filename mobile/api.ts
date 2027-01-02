import { File, Paths, UploadType } from "expo-file-system";
import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

const web = Platform.OS === "web";
// Web chỉ dùng để test: lưu phiên trong localStorage
const Store = web ? {
  getItemAsync: async (k: string) => localStorage.getItem(k),
  setItemAsync: async (k: string, v: string) => localStorage.setItem(k, v),
  deleteItemAsync: async (k: string) => localStorage.removeItem(k),
} : SecureStore;

let base = "";
let access = "";
type Tokens = { access_token: string; refresh_token: string };

async function send(path: string, init: RequestInit = {}) {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  if (access) headers.Authorization = `Bearer ${access}`;
  if (typeof init.body === "string") headers["Content-Type"] = "application/json";
  try {
    return await fetch(base + path, { ...init, headers });
  } catch (e) {
    throw new Error(`Không kết nối được máy chủ. Kiểm tra backend và địa chỉ tunnel. (${(e as Error).message})`);
  }
}

async function read<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body: any = await response.json().catch(() => null);
  if (!response.ok || !body) throw Object.assign(new Error(body?.message ?? `Máy chủ trả lỗi ${response.status}`), { code: body?.code });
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

/** Gửi tệp bằng bộ tải lên của hệ điều hành, không nạp cả tệp vào bộ nhớ JavaScript. */
export async function uploadFile(uri: string) {
  if (web) {
    const blob = await (await fetch(uri)).blob();
    const form = new FormData();
    form.append("file", blob, `upload.${blob.type.split("/")[1] || "jpg"}`);
    return request<{ id: number }>("/files", { method: "POST", body: form });
  }
  const post = () => new File(uri).upload(`${base}/files`, {
    uploadType: UploadType.MULTIPART,
    fieldName: "file",
    headers: { Authorization: `Bearer ${access}` },
  }).catch((e: Error) => { throw new Error(`Không gửi được tệp: ${e.message}`); });
  let result = await post();
  if (result.status === 401 && (await refresh())) result = await post();
  return read<{ id: number }>(new Response(result.body, { status: result.status }));
}

/** Ảnh cần đăng nhập: tải về bộ nhớ đệm rồi trả đường dẫn tệp cho <Image>. */
export async function downloadImage(path: string, name: string) {
  let response = await send(path);
  if (response.status === 401 && (await refresh())) response = await send(path);
  if (!response.ok) await read(response);
  if (web) return URL.createObjectURL(await response.blob());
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
