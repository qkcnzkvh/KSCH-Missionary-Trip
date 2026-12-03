"use client";

// 웹툰형 스토리보드 뷰어: 장면(컷) → 대사(showSay 일 때만, 글씨만) → 행동 지문 순서로 보여 주고,
// 화살표·스와이프·키보드 방향키로 장면을 넘깁니다. 넘길 때는 왼쪽 경첩을 따라 책장이 넘어가는 효과를 줍니다.
import { useReducedMotion } from "framer-motion";
import Link from "next/link";
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ChevronRightIcon } from "@/components/Icons";
import type { Scene } from "@/lib/storyboard";

const FLIP_MS = 600;

function ScenePage({ scene, index, total, showSay }: { scene: Scene; index: number; total: number; showSay: boolean }) {
  const says = showSay ? scene.blocks.filter((b) => b.k === "say") : [];
  const notes = scene.blocks.filter((b) => b.k !== "say");
  return (
    <div className="rounded-card bg-white p-3 shadow-card">
      <div className="mx-1 mb-2 flex items-baseline justify-between gap-2">
        <div className="text-[13px] font-bold leading-snug text-brand">
          {scene.title}
          {scene.part && <span className="ml-1 text-taupe">({scene.part})</span>}
        </div>
        <div className="shrink-0 text-[13px] text-taupe">
          장면 {index + 1}/{total}
        </div>
      </div>

      <div className="overflow-hidden rounded-md bg-cream">
        {/* 이미지 바탕(회색빛 흰색)을 multiply 로 섞어 앱 배경색(cream)과 맞춥니다. 검은 선·노란 왕관·검은 커튼은 그대로 보입니다. */}
        <img src={scene.image} alt={scene.alt} className="block h-auto w-full mix-blend-multiply" decoding="async" />
      </div>

      {/* 대사: 말풍선 없이 글씨만 */}
      {says.length > 0 && (
        <div className="mx-1 mt-4 space-y-3">
          {says.map((b, i) =>
            b.k === "say" ? (
              <div key={i}>
                {b.who && <div className="mb-0.5 text-[13px] font-bold text-brand">{b.who}</div>}
                <p className="whitespace-pre-line break-keep text-[19px] font-semibold leading-8">{b.t}</p>
              </div>
            ) : null,
          )}
        </div>
      )}

      {/* 행동 지문·팀원 역할: 이미지 아래 별도 설명 영역 */}
      {notes.length > 0 && (
        <div className="mt-3 space-y-2 rounded-xl bg-cream p-3 text-[15px] leading-relaxed text-taupe">
          {notes.map((b, i) =>
            b.k === "act" ? (
              <p key={i} className="whitespace-pre-line break-keep">
                {b.t}
              </p>
            ) : b.k === "role" ? (
              <div key={i}>
                <div className="text-[13px] font-bold text-brand">[팀원 역할]</div>
                {b.t.map((line, j) => (
                  <p key={j} className="break-keep">
                    {line}
                  </p>
                ))}
              </div>
            ) : null,
          )}
        </div>
      )}
    </div>
  );
}

export default function Storyboard({ scenes, scriptHref, showSay = true }: { scenes: Scene[]; scriptHref?: string; showSay?: boolean }) {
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
              <ScenePage scene={scenes[i]} index={i} total={total} showSay={showSay} />
            </div>
          ))}
        </div>
      </div>
      <div className="mt-4">{nav}</div>
      {scriptHref && (
        <Link
          href={scriptHref}
          className="mt-6 flex min-h-12 items-center justify-center rounded-full border-2 border-brand px-5 text-base font-bold text-brand"
        >
          전체 스크립트 보기
        </Link>
      )}
    </div>
  );
}
