"use client";

// 웹툰형 스토리보드 뷰어: 컷 이미지를 한 장씩 보여 주고,
// 화살표·스와이프·키보드 방향키로 장면을 넘깁니다. 넘길 때는 왼쪽 경첩을 따라 책장이 넘어가는 효과를 줍니다.
import { useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ChevronRightIcon } from "@/components/Icons";
import type { Scene } from "@/lib/storyboard";

const FLIP_MS = 600;

function ScenePage({ scene }: { scene: Scene }) {
  // 컷 이미지만 보여 줍니다. 바탕(회색빛 흰색)은 multiply 로 앱 배경색(cream)과 맞춥니다.
  return (
    <div className="overflow-hidden rounded-card bg-cream shadow-card">
      <img src={scene.image} alt={scene.alt} className="block h-auto w-full mix-blend-multiply" decoding="async" />
    </div>
  );
}

export default function Storyboard({ scenes }: { scenes: Scene[] }) {
  const [cur, setCur] = useState(0);
  const [to, setTo] = useState<number | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const touchX = useRef<number | null>(null);
  const reduce = useReducedMotion();
  const total = scenes.length;

  const go = useCallback(
    (d: number) => {
      if (to !== null) return;
      const j = cur + d;
      if (j < 0 || j >= total) return;
      if (reduce) setCur(j);
      else setTo(j);
      const top = box.current?.getBoundingClientRect().top ?? 0;
      if (top < 0) box.current?.scrollIntoView({ block: "start" });
    },
    [cur, to, total, reduce],
  );

  // 책장 넘김: 다음 장면은 현재 쪽이 왼쪽 경첩을 따라 넘어가고, 이전 장면은 이전 쪽이 되돌아와 덮습니다.
  useLayoutEffect(() => {
    if (to === null || !box.current) return;
    const curEl = box.current.querySelector<HTMLElement>(`[data-idx="${cur}"]`);
    const toEl = box.current.querySelector<HTMLElement>(`[data-idx="${to}"]`);
    if (!curEl || !toEl) return;
    const forward = to > cur;
    const flipper = forward ? curEl : toEl;
    curEl.style.zIndex = forward ? "2" : "1";
    toEl.style.zIndex = forward ? "1" : "2";
    const open = { transform: "rotateY(0deg)", filter: "brightness(1)" };
    const shut = { transform: "rotateY(-100deg)", filter: "brightness(0.85)" };
    const anim = flipper.animate(forward ? [open, shut] : [shut, open], {
      duration: FLIP_MS,
      easing: "cubic-bezier(.45,.05,.3,1)",
      fill: "both",
    });
    anim.onfinish = () => {
      setCur(to);
      setTo(null);
    };
    return () => anim.cancel();
  }, [to, cur]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight") go(1);
      if (e.key === "ArrowLeft") go(-1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  const shown = to === null ? [cur] : [cur, to];
  const label = `${cur + 1} / ${total}`;

  const nav = (
    <div className="flex items-center justify-between gap-3">
      <button
        type="button"
        onClick={() => go(-1)}
        disabled={cur === 0}
        aria-label="이전 장면"
        className="flex h-12 w-14 items-center justify-center rounded-full bg-brand text-white disabled:opacity-30"
      >
        <ChevronRightIcon className="h-6 w-6 rotate-180" />
      </button>
      <span className="text-sm font-semibold text-taupe" aria-live="polite">
        {label}
      </span>
      <button
        type="button"
        onClick={() => go(1)}
        disabled={cur === total - 1}
        aria-label="다음 장면"
        className="flex h-12 w-14 items-center justify-center rounded-full bg-brand text-white disabled:opacity-30"
      >
        <ChevronRightIcon className="h-6 w-6" />
      </button>
    </div>
  );

  return (
    <div>
      {nav}
      <div className="mt-2 h-1 overflow-hidden rounded-full bg-sand/40" aria-hidden>
        <div className="h-full rounded-full bg-brand transition-[width] duration-300" style={{ width: `${((cur + 1) / total) * 100}%` }} />
      </div>
      <div
        ref={box}
        className="mt-3 scroll-mt-2"
        style={{ perspective: "1400px" }}
        onTouchStart={(e) => {
          touchX.current = e.touches[0].clientX;
        }}
        onTouchEnd={(e) => {
          if (touchX.current === null) return;
          const dx = e.changedTouches[0].clientX - touchX.current;
          touchX.current = null;
          if (Math.abs(dx) > 50) go(dx < 0 ? 1 : -1);
        }}
      >
        <div className="grid">
          {shown.map((i) => (
            <div key={i} data-idx={i} style={{ gridArea: "1 / 1", transformOrigin: "left center", backfaceVisibility: "hidden" }}>
              <ScenePage scene={scenes[i]} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
