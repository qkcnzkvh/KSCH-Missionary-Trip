"use client";

import { motion, useReducedMotion } from "framer-motion";

// 앱을 처음 열었을 때(로그인 확인 중) 보이는 화면. 앱 아이콘에 쓰인 그림(비행기를 탄 캐릭터와 "열방을 향해")을 크게 보여 줍니다.
// 그림 배경이 흰색이라 화면 배경도 흰색으로 맞춰 네모난 경계가 보이지 않게 합니다.
export default function SplashScreen() {
  const reduce = useReducedMotion();
  return (
    <div role="status" aria-live="polite" className="flex min-h-screen flex-col items-center justify-center gap-4 bg-white px-5">
      <motion.div
        initial={reduce ? false : { opacity: 0, scale: 0.92 }}
        animate={reduce ? { opacity: 1 } : { opacity: 1, scale: 1 }}
        transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/splash-art.jpg"
          alt="열방을 향해"
          width={720}
          height={720}
          className="h-auto w-[min(86vw,400px)]"
        />
      </motion.div>
      <motion.div
        animate={reduce ? undefined : { opacity: [0.45, 1, 0.45] }}
        transition={reduce ? undefined : { duration: 1.4, repeat: Infinity, ease: "easeInOut" }}
        className="text-sm text-taupe"
      >
        불러오는 중…
      </motion.div>
    </div>
  );
}
