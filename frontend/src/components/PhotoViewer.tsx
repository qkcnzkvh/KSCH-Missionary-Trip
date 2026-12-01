"use client";

import { useEffect, useRef } from "react";
import { ChevronRightIcon, CloseIcon } from "@/components/Icons";
import { photoUrl, type Photo } from "@/lib/education";

// 사진을 화면 가득 보여주는 뷰어. Esc 로 닫기, 좌우 방향키·스와이프로 넘기기를 지원하고
// 닫으면 열기 전에 있던 버튼으로 포커스를 돌려줍니다.
export default function PhotoViewer({
  photos,
  index,
  title,
  onChange,
  onClose,
}: {
  photos: Photo[];
  index: number;
  title: string;
  onChange: (i: number) => void;
  onClose: () => void;
}) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const touchX = useRef<number | null>(null);
  const photo = photos[index];
  const hasPrev = index > 0;
  const hasNext = index < photos.length - 1;

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // 뒤 화면이 같이 스크롤되지 않도록
    return () => {
      document.body.style.overflow = prevOverflow;
      opener?.focus();
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowLeft" && hasPrev) onChange(index - 1);
      if (e.key === "ArrowRight" && hasNext) onChange(index + 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [index, hasPrev, hasNext, onChange, onClose]);

  if (!photo) return null;

  const navBtn =
    "absolute top-1/2 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full bg-white/90 text-brand-deep";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`${title} 사진 보기`}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/95"
      onTouchStart={(e) => (touchX.current = e.touches[0].clientX)}
      onTouchEnd={(e) => {
        if (touchX.current === null) return;
        const dx = e.changedTouches[0].clientX - touchX.current;
        touchX.current = null;
        if (dx > 60 && hasPrev) onChange(index - 1);
        if (dx < -60 && hasNext) onChange(index + 1);
      }}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={photoUrl(photo.id)}
        alt={`${title} ${index + 1}번째 사진`}
        width={photo.width}
        height={photo.height}
        className="max-h-full max-w-full object-contain"
      />

      <button
        ref={closeRef}
        type="button"
        onClick={onClose}
        aria-label="닫기"
        className="absolute right-3 top-3 flex h-11 w-11 items-center justify-center rounded-full bg-white/90 text-brand-deep"
      >
        <CloseIcon className="h-5 w-5" />
      </button>
      <div aria-live="polite" className="absolute left-0 right-0 top-4 text-center text-sm font-semibold text-white">
        {index + 1} / {photos.length}
      </div>
      {hasPrev && (
        <button type="button" onClick={() => onChange(index - 1)} aria-label="이전 사진" className={`${navBtn} left-3`}>
          <ChevronRightIcon className="h-5 w-5 rotate-180" />
        </button>
      )}
      {hasNext && (
        <button type="button" onClick={() => onChange(index + 1)} aria-label="다음 사진" className={`${navBtn} right-3`}>
          <ChevronRightIcon className="h-5 w-5" />
        </button>
      )}
    </div>
  );
}
