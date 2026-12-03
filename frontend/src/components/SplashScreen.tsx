"use client";

import { motion, useReducedMotion } from "framer-motion";

// 앱을 처음 열었을 때(로그인 확인 중) 보이는 화면. 앱 아이콘과 이름을 보여 줍니다.
export default function SplashScreen() {
  const reduce = useReducedMotion();
  return (
    <div role="status" aria-live="polite" className="flex min-h-screen flex-col items-center justify-center gap-5 bg-cream px-5">
      <motion.div
        initial={reduce ? false : { opacity: 0, scale: 0.9 }}
        animate={reduce ? { opacity: 1 } : { opacity: 1, scale: 1 }}
        transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
        className="flex flex-col items-center gap-4"
      >
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/icon-192.png" alt="" width={96} height={96} className="h-24 w-24 rounded-[22px] shadow-card" />
        <div className="text-2xl font-bold text-brand-deep">열방을향해</div>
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
