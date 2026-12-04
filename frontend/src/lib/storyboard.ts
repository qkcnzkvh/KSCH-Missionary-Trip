// 스토리보드 공통 형식과 사역별 연결.
// 대본 데이터는 사역마다 파일을 따로 둡니다(storyboard-a.ts, storyboard-b.ts). 대사·지문은 원래 대본 그대로 두세요.
// 화면에서는 대사(say)는 컷 이미지 아래 큰 글씨로(storyboard.showSay 가 true 일 때),
// 지문(act)·팀원 역할(role)은 그 아래 설명 영역에 나옵니다.
import { cutUrl, type MinistryDetail } from "@/lib/ministries";
import { SCENES_A } from "@/lib/storyboard-a";
import { SCENES_B } from "@/lib/storyboard-b";

export type Block =
  | { k: "say"; who?: string; t: string } // 대사 (who: 말하는 사람 또는 대본 번호)
  | { k: "act"; t: string; top?: boolean } // 행동 지문 (top: true 면 컷 이미지 위에 표시)
  | { k: "role"; t: string[] }; // [팀원 역할]

export type Scene = {
  title: string; // 대본의 번호·제목
  part?: string; // 같은 제목이 여러 장면으로 나뉠 때의 표시 (예: 1/2)
  image: string; // 컷 이미지 (public/storyboard)
  alt: string; // 그림 설명 (스크린리더용)
  width?: number; // 그림 크기(있으면 로딩 중 화면이 밀리지 않음)
  height?: number;
  blocks: Block[];
};

export type Storyboard = {
  name: string; // 화면에 보이는 이름
  // 컷 이미지 아래에 대사 글씨를 보여 줄지. 이미지 안 말풍선이 원문 대사를 다 담고 있을 때만 false.
  showSay: boolean;
  // true 면 뷰어에 컷 이미지만 보여 주고(같은 이미지가 이어지는 장면은 한 장으로 합침), 대사·지문은 '전체 스크립트 보기'에서만 봅니다.
  imageOnly?: boolean;
  scenes: Scene[];
};

// 코드에 들어 있는 컷 이미지 크기 (public/storyboard)
const SIZES: Record<string, [number, number]> = {
  "/storyboard/cut-1.webp": [454, 376], "/storyboard/cut-2.webp": [452, 376], "/storyboard/cut-3.webp": [446, 376],
  "/storyboard/cut-4.webp": [454, 376], "/storyboard/cut-5.webp": [452, 376], "/storyboard/cut-6.webp": [446, 376],
  "/storyboard/b/cut-1.webp": [415, 300], "/storyboard/b/cut-2.webp": [416, 300], "/storyboard/b/cut-3.webp": [415, 228],
  "/storyboard/b/cut-4.webp": [416, 228], "/storyboard/b/cut-5.webp": [415, 224], "/storyboard/b/cut-6.webp": [416, 224],
  "/storyboard/b/cut-7.webp": [415, 480], "/storyboard/b/cut-8.webp": [416, 195], "/storyboard/b/cut-9.webp": [416, 277],
};
const sized = (scenes: Scene[]): Scene[] =>
  scenes.map((sc) => {
    const z = SIZES[sc.image];
    return z ? { ...sc, width: z[0], height: z[1] } : sc;
  });

const CROWN: Storyboard = { name: "왕관 만들기", showSay: false, imageOnly: true, scenes: sized(SCENES_A) };
const LOOK: Storyboard = { name: "하나님의 시선", showSay: true, imageOnly: true, scenes: sized(SCENES_B) };

// 사역 제목으로 알맞은 스토리보드를 찾습니다. 제목에 "어린이" 뒤로 B 가 들어가면(예: 어린이사역 B, 어린이 사역 - B) B, 그 밖에 '어린이' 가 들어가면 A.
export function findStoryboard(ministryTitle: string): Storyboard | null {
  if (/어린이.*B/i.test(ministryTitle)) return LOOK;
  if (ministryTitle.includes("어린이")) return CROWN;
  return null;
}

export function hasStoryboard(ministryTitle: string): boolean {
  return findStoryboard(ministryTitle) !== null;
}

// 전체 대본에서 말하는 사람 표시: 번호(1)) 는 그대로, 이름(진행 멘트)은 [ ] 로 감쌉니다.
export function whoLabel(who: string): string {
  return /^\d/.test(who) ? who : `[${who}]`;
}

// 사역 화면·대본 화면이 보여 줄 스토리보드를 정합니다.
//  1) 관리자가 컷 이미지를 올려 등록한 사역이면 그 컷을 씁니다(대본은 등록한 전체 대본).
//  2) 아니면 제목으로 코드에 들어 있는 스토리보드(어린이사역 A·B)를 찾습니다.
export function boardForMinistry(m: Pick<MinistryDetail, "title" | "cuts" | "script">): {
  board: Storyboard | null;
  registered: boolean; // 등록(DB)한 스토리보드인지
  hasScript: boolean; // '전체 스크립트 보기'를 보여 줄지
} {
  if (m.cuts.length > 0) {
    const board: Storyboard = {
      name: m.title,
      showSay: false,
      imageOnly: true,
      scenes: m.cuts.map((c, i) => ({ image: cutUrl(c.id), alt: `${m.title} 컷 ${i + 1}`, width: c.width, height: c.height, title: `컷 ${i + 1}`, blocks: [] })),
    };
    return { board, registered: true, hasScript: !!m.script };
  }
  const board = findStoryboard(m.title);
  return { board, registered: false, hasScript: board !== null };
}
