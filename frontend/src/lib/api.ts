import { invalidateAll } from "@/lib/cache";

// 백엔드 API 호출 공통 함수. 모든 요청은 /api/v1 아래로 보내며 쿠키를 함께 전송합니다.
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return detail;
  // FastAPI 검증 오류(422)는 배열 형태 → 첫 번째 메시지만 사용
  if (Array.isArray(detail) && detail[0]?.msg) {
    return String(detail[0].msg).replace(/^Value error, /, "");
  }
  return `요청 실패 (${status})`;
}

const isWrite = (method?: string) => !!method && method.toUpperCase() !== "GET";

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/v1${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(errorMessage(body, res.status), res.status);
  }
  // 데이터를 바꾸는 요청이 성공하면 캐시된 조회 결과는 더 이상 믿을 수 없으니 새로 받게 합니다.
  if (isWrite(init?.method)) invalidateAll();
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

// 사진 같은 파일 업로드(multipart). Content-Type 은 브라우저가 경계값과 함께 자동으로 정합니다.
export async function upload<T>(path: string, form: FormData, method: "POST" | "PUT" = "POST"): Promise<T> {
  const res = await fetch(`/api/v1${path}`, { method, body: form, credentials: "include" });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(errorMessage(body, res.status), res.status);
  }
  invalidateAll();
  return res.json() as Promise<T>;
}

export const put = <T,>(path: string, body: unknown) =>
  api<T>(path, { method: "PUT", body: JSON.stringify(body) });

export const del = (path: string) => api<void>(path, { method: "DELETE" });

export const post = <T,>(path: string, body?: unknown) =>
  api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const patch = <T,>(path: string, body: unknown) =>
  api<T>(path, { method: "PATCH", body: JSON.stringify(body) });
