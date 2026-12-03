// 스토리보드 공통 형식과 사역별 연결. 사역마다 컷 이미지를 순서대로 둡니다(storyboard-a.ts, storyboard-b.ts).
import { SCENES_A } from "@/lib/storyboard-a";
import { SCENES_B } from "@/lib/storyboard-b";

export type Scene = {
  image: string; // 컷 이미지 (public/storyboard)
  alt: string; // 그림 설명 (스크린리더용)
};

export type Storyboard = {
  name: string;
  scenes: Scene[];
};

const CROWN: Storyboard = { name: "왕관 만들기", scenes: SCENES_A };
const LOOK: Storyboard = { name: "하나님의 시선", scenes: SCENES_B };

// 사역 제목으로 알맞은 스토리보드를 찾습니다. 제목에 "어린이" 뒤로 B 가 들어가면(예: 어린이사역 B, 어린이 사역 - B) B, 그 밖에 '어린이' 가 들어가면 A.
export function findStoryboard(ministryTitle: string): Storyboard | null {
  if (/어린이.*B/i.test(ministryTitle)) return LOOK;
  if (ministryTitle.includes("어린이")) return CROWN;
  return null;
}
