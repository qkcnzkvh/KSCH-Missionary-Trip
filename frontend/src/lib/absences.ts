export type AbsenceStatus = "submitted" | "confirmed";

export type Absence = {
  id: number;
  absence_date: string; // YYYY-MM-DD
  reason: string;
  status: AbsenceStatus;
  meeting_id: number | null;
  meeting_title: string | null;
  created_at: string;
  confirmed_at: string | null;
};

export type AdminAbsence = Absence & {
  user_id: number;
  user_name: string;
  user_phone: string | null;
  from_notion: boolean; // Notion 동기화가 만든 사유
  notion_new: boolean; // 동기화가 새로 만들었거나 고쳤고 아직 관리자가 보지 않음
};

// 상태는 색과 함께 항상 글자로도 표시합니다.
export const ABSENCE_LABEL: Record<AbsenceStatus, string> = {
  submitted: "확인 대기",
  confirmed: "확인됨",
};

export const REASON_MAX = 500;
export const PAST_DAYS_ALLOWED = 7;
export const FUTURE_DAYS_ALLOWED = 365;
