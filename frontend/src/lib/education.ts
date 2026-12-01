export type Photo = { id: number; width: number; height: number };

export type EducationSummary = {
  id: number;
  title: string;
  created_at: string;
  photo_count: number;
  cover_photo_id: number | null;
  is_checked: boolean;
};

export type EducationDetail = EducationSummary & {
  description: string | null;
  photos: Photo[];
};

// 업로드 제한 (서버와 같은 값)
export const MAX_PHOTOS = 10;
export const MAX_PHOTO_MB = 10;
export const ACCEPT = "image/jpeg,image/png,image/webp";

export const photoUrl = (id: number) => `/api/v1/education/photos/${id}`;

// 관리자가 만드는 태그. 올릴 때 고르면 "태그 번호" 제목이 자동으로 붙습니다.
export type EducationTag = { id: number; name: string; next_title: string };
