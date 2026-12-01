import type { Role } from "@/lib/roles";
// 공지가 바뀌면(읽음·작성·삭제) 상단 벨의 안 읽은 수를 다시 불러오도록 알립니다.
export const NOTICES_CHANGED = "notices:changed";
export const notifyNoticesChanged = () => window.dispatchEvent(new Event(NOTICES_CHANGED));

// 공지사항 API 응답 타입
export type NoticeSummary = {
  id: number;
  title: string;
  is_pinned: boolean;
  author_name: string | null;
  created_at: string;
  is_read: boolean;
};

export type NoticeDetail = NoticeSummary & {
  content: string;
  updated_at: string;
};

export type NoticeReader = {
  id: number;
  name: string;
  phone: string | null;
  role: Role;
  read_at: string | null;
};

export type NoticeReads = {
  total: number;
  read_count: number;
  members: NoticeReader[];
};
