const BASE = import.meta.env?.VITE_API_URL ?? "http://localhost:8000";
const KEY = "refresh_token";

export type User = { id: number; email: string; role: string };
type Tokens = { access_token: string; refresh_token: string };

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let access = "";

async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (access) headers.set("Authorization", `Bearer ${access}`);
  if (typeof init.body === "string") headers.set("Content-Type", "application/json");
  try {
    return await fetch(BASE + path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Không kết nối được máy chủ. Kiểm tra backend đã chạy chưa.");
  }
}

async function read<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, body?.message ?? "Yêu cầu không thực hiện được");
  return body as T;
}

function save(tokens: Tokens) {
  access = tokens.access_token;
  localStorage.setItem(KEY, tokens.refresh_token);
}

export function clearSession() {
  access = "";
  localStorage.removeItem(KEY);
  globalThis.dispatchEvent?.(new Event("session-end"));
}

export const SESSION_KEY = KEY;

// Refresh token chỉ dùng được một lần: mỗi lúc chỉ một lời gọi, kể cả giữa nhiều tab.
let refreshing: Promise<boolean> | null = null;

async function doRefresh(): Promise<boolean> {
  const token = localStorage.getItem(KEY); // đọc trong khóa để lấy token mới nhất
  if (!token) return false;
  const response = await send("/auth/refresh", { method: "POST", body: JSON.stringify({ refresh_token: token }) });
  if (response.status === 401 || response.status === 403) {
    clearSession();
    return false;
  }
  save(await read<Tokens>(response));
  return true;
}

function refresh(): Promise<boolean> {
  refreshing ??= (async () => {
    try {
      return globalThis.navigator?.locks
        ? await navigator.locks.request("refresh", doRefresh)
        : await doRefresh();
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

/** Dùng cho mọi API cần đăng nhập: gặp 401 thì làm mới token rồi thử lại một lần. */
async function authorized(path: string, init?: RequestInit): Promise<Response> {
  const response = await send(path, init);
  return response.status === 401 && (await refresh()) ? send(path, init) : response;
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  return read<T>(await authorized(path, init));
}

export async function fetchBlob(path: string): Promise<Blob> {
  const response = await authorized(path);
  if (!response.ok) await read(response);
  return response.blob();
}

export async function download(path: string, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await fetchBlob(path));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export async function restore(): Promise<User | null> {
  return (await refresh()) ? request<User>("/auth/me") : null;
}

export async function login(email: string, password: string): Promise<User> {
  access = "";
  save(await read<Tokens>(await send("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) })));
  return request<User>("/auth/me");
}

export async function register(email: string, password: string): Promise<User> {
  access = "";
  await read(await send("/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }));
  return login(email, password);
}

export async function logout() {
  try {
    await request("/auth/logout", { method: "POST" });
  } finally {
    clearSession();
  }
}
