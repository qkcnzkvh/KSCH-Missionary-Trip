export type MinistrySummary = { id: number; title: string; summary: string };
export type MinistryCut = { id: number; width: number; height: number };
export type MinistryDetail = MinistrySummary & {
  description: string | null;
  script: string | null; // 전체 대본 (스토리보드의 '전체 스크립트 보기')
  cuts: MinistryCut[]; // 스토리보드 컷 이미지 (순서대로). 비어 있으면 일반 사역 화면
  created_at: string;
};

export const MAX_CUTS = 30; // 서버와 같은 값
export const CUTS_PER_UPLOAD = 10; // 서버가 한 번에 받는 장수
export const cutUrl = (id: number) => `/api/v1/ministries/cuts/${id}`;
