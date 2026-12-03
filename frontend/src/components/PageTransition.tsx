"use client";

import { motion, useReducedMotion, type Variants } from "framer-motion";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

// 화면이 바뀔 때 갑자기 뚝 바뀌지 않도록 메뉴 성격에 맞는 효과를 줍니다.
//  - fade  : 하단 탭의 첫 화면(홈·공지·교육·사역·내 정보·출석)끼리 오갈 때. 가장 조용한 전환
//  - slide : 목록 → 상세처럼 한 단계 깊이 들어갈 때(오른쪽에서), 되돌아올 때(왼쪽에서). 작성·수정 화면도 여기에 속함
//  - zoom  : 교육(오늘의 선교) 자료를 열 때. 사진을 가까이 들여다보는 느낌
// 모바일에서 부드럽도록 transform 과 opacity 만 움직이고(레이아웃 계산 없음), 거리는 작게, 시간은 0.25초 안팎으로 합니다.
// 기기에서 '동작 줄이기'를 켜 두었다면 움직임 없이 아주 짧게 나타나기만 합니다.
type Kind = "fade" | "slide-forward" | "slide-back" | "zoom";

const TAB_ROOTS = ["/", "/notices", "/education", "/ministries", "/me", "/attendance"];
const EASE = [0.22, 1, 0.36, 1] as const;

function depth(path: string): number {
  return path.split("/").filter(Boolean).length;
}

function kindFor(prev: string | null, next: string): Kind {
  if (prev === null) return "fade";
  const isTab = (p: string) => TAB_ROOTS.includes(p);
  if (isTab(prev) && isTab(next)) return "fade";
  const d = depth(next) - depth(prev);
  // 교육 자료를 열 때는 확대 효과 (목록 → 자료)
  if (d > 0 && next.startsWith("/education/") && !next.startsWith("/education/new")) return "zoom";
  if (d > 0) return "slide-forward";
  if (d < 0) return "slide-back";
  return "fade";
}

const variants: Record<Kind, Variants> = {
  fade: {
    hidden: { opacity: 0, y: 6 },
    show: { opacity: 1, y: 0, transition: { duration: 0.22, ease: EASE } },
  },
  "slide-forward": {
    hidden: { opacity: 0, x: 28 },
    show: { opacity: 1, x: 0, transition: { duration: 0.26, ease: EASE } },
  },
  "slide-back": {
    hidden: { opacity: 0, x: -28 },
    show: { opacity: 1, x: 0, transition: { duration: 0.26, ease: EASE } },
  },
  zoom: {
    hidden: { opacity: 0, scale: 0.94 },
    show: { opacity: 1, scale: 1, transition: { duration: 0.28, ease: EASE } },
  },
};

const reduced: Variants = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { duration: 0.12 } },
};

export default function PageTransition({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const reduce = useReducedMotion();
  const prev = useRef<string | null>(null);
  const kind = useRef<Kind>("fade");
  const firstPage = useRef(true);

  // 경로가 바뀐 렌더에서만 효과 종류를 다시 정합니다. (같은 화면이 다시 그려질 때는 그대로)
  if (prev.current !== pathname) {
    kind.current = kindFor(prev.current, pathname);
    prev.current = pathname;
  }
  // 첫 접속 때는 이미 화면이 떠 있으므로 효과를 건너뜁니다 (깜빡임 방지)
  const skip = firstPage.current;
  useEffect(() => {
    firstPage.current = false;
  }, []);

  return (
    <motion.div key={pathname} variants={reduce ? reduced : variants[kind.current]} initial={skip ? false : "hidden"} animate="show">
      {children}
    </motion.div>
  );
}
