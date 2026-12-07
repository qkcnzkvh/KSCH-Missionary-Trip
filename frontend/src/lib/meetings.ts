import type { Role } from "@/lib/roles";
import type { Tone } from "@/components/ui";

export type AttendanceStatus = "present" | "late" | "absent";

export type Meeting = {
  id: number;
  title: string;
  date: string; // YYYY-MM-DD
  start_time: string; // HH:MM:SS
  location: string | null;
  description: string | null;
  my_status: AttendanceStatus | null;
};

export type RosterEntry = {
  user_id: number;
  name: string;
  phone: string | null;
  role: Role;
  status: AttendanceStatus | null;
  note: string | null;
};

export type Roster = { meeting: Meeting; entries: RosterEntry[] };

export type MyAttendance = {
  total_meetings: number;
  present: number;
  late: number;
  absent: number;
  items: { meeting_id: number; title: string; date: string; status: AttendanceStatus; note: string | null }[];
};

export type AttendanceSummary = {
  total_meetings: number;
  members: { user_id: number; name: string; phone: string | null; present: number; late: number; absent: number }[];
};

export const STATUS_LABEL: Record<AttendanceStatus, string> = {
  present: "출석",
  late: "지각",
  absent: "결석",
};

// 상태는 색과 함께 항상 글자로도 표시합니다.
export const STATUS_TONE: Record<AttendanceStatus, Tone> = {
  present: "brand",
  late: "muted",
  absent: "rose",
};

export const STATUSES: AttendanceStatus[] = ["present", "late", "absent"];

// 출석률 = (출석 횟수 ÷ 전체 횟수) × 100. 지각은 출석 횟수에 넣지 않습니다.
export function attendanceRate(present: number, total: number): number {
  return total > 0 ? Math.round((present / total) * 100) : 0;
}

// 출석 현황에서 결석을 눌렀을 때 보여 주는 결석한 날
export type AbsenceDay = { date: string; title: string; reason: string | null };
