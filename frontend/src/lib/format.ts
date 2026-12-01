// 입력 중인 전화번호를 010-1234-5678 형태로 보여줍니다. (서버에는 숫자만 보내도 되고, 하이픈이 있어도 서버가 정리합니다)
export function formatPhone(value: string): string {
  const d = value.replace(/\D/g, "").slice(0, 11);
  if (d.length < 4) return d;
  if (d.length < 8) return `${d.slice(0, 3)}-${d.slice(3)}`;
  if (d.length <= 10) return `${d.slice(0, 3)}-${d.slice(3, 6)}-${d.slice(6)}`;
  return `${d.slice(0, 3)}-${d.slice(3, 7)}-${d.slice(7)}`;
}

const pad = (n: number) => String(n).padStart(2, "0");

export function formatDate(iso: string): string {
  const d = new Date(iso);
  return `${d.getFullYear()}.${pad(d.getMonth() + 1)}.${pad(d.getDate())}`;
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return `${formatDate(iso)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

// 오늘 / 어제 / n일 전 (일주일이 넘으면 날짜)
export function relativeDay(iso: string): string {
  const d = new Date(iso);
  const now = new Date();
  const start = (x: Date) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((start(now) - start(d)) / 86400000);
  if (diff <= 0) return "오늘";
  if (diff === 1) return "어제";
  if (diff < 7) return `${diff}일 전`;
  return formatDate(iso);
}

// ---- 모임 날짜·시간 (서버는 "2026-12-06", "14:00:00" 형태로 보냄) ----
const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

// "YYYY-MM-DD" 를 브라우저 시간대에 흔들리지 않는 로컬 날짜로 변환
export function parseDate(ymd: string): Date {
  const [y, m, d] = ymd.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function toYmd(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function formatMeetingDate(ymd: string): string {
  const d = parseDate(ymd);
  return `${d.getMonth() + 1}월 ${d.getDate()}일 (${WEEKDAYS[d.getDay()]})`;
}

export function formatMeetingTime(hms: string): string {
  const [h, m] = hms.split(":").map(Number);
  const period = h < 12 ? "오전" : "오후";
  return `${period} ${h % 12 === 0 ? 12 : h % 12}:${pad(m)}`;
}

// 오늘이면 "오늘", 앞으로면 "D-3", 지났으면 null
export function dDay(ymd: string): string | null {
  const t = new Date();
  const today = new Date(t.getFullYear(), t.getMonth(), t.getDate()).getTime();
  const diff = Math.round((parseDate(ymd).getTime() - today) / 86400000);
  if (diff === 0) return "오늘";
  return diff > 0 ? `D-${diff}` : null;
}
