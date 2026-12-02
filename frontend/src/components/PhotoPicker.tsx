"use client";

import { useEffect, useMemo, useState } from "react";
import { CloseIcon, PlusIcon } from "@/components/Icons";
import { Message } from "@/components/ui";
import { ACCEPT, MAX_PHOTO_MB } from "@/lib/education";

const ALLOWED = ACCEPT.split(",");

// 올릴 사진을 고르고 미리 보는 컴포넌트. 형식·용량·장수는 서버도 다시 검사하지만,
// 여기서 먼저 알려 주면 큰 파일을 올리다 실패하는 일이 없습니다.
export default function PhotoPicker({
  files,
  onChange,
  max,
  action,
}: {
  files: File[];
  onChange: (files: File[]) => void;
  max: number; // 더 고를 수 있는 최대 장수
  action?: React.ReactNode; // '사진 선택' 버튼과 같은 줄 오른쪽에 둘 버튼 (예: 등록)
}) {
  const [error, setError] = useState<string | null>(null);

  const previews = useMemo(() => files.map((f) => URL.createObjectURL(f)), [files]);
  useEffect(() => () => previews.forEach((u) => URL.revokeObjectURL(u)), [previews]);

  function add(e: React.ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(e.target.files ?? []);
    e.target.value = ""; // 같은 파일을 다시 고를 수 있게 초기화
    const problems: string[] = [];
    const ok: File[] = [];
    for (const f of picked) {
      if (!ALLOWED.includes(f.type)) problems.push(`'${f.name}' 은(는) JPEG, PNG, WebP 사진이 아닙니다.`);
      else if (f.size > MAX_PHOTO_MB * 1024 * 1024) problems.push(`'${f.name}' 은(는) ${MAX_PHOTO_MB}MB를 넘습니다.`);
      else ok.push(f);
    }
    const room = max - files.length;
    if (ok.length > room) problems.push(`사진은 ${max}장까지 올릴 수 있어 ${ok.length - room}장은 제외했습니다.`);
    setError(problems.length ? problems.join(" ") : null);
    onChange([...files, ...ok.slice(0, Math.max(room, 0))]);
  }

  const full = files.length >= max;

  return (
    <div>
      <div className="mb-1.5 text-sm font-bold">
        사진 <span className="font-semibold text-taupe">({files.length}/{max}장 · 한 장당 {MAX_PHOTO_MB}MB 이하)</span>
      </div>

      {files.length > 0 && (
        <ul className="mb-3 grid grid-cols-3 gap-2">
          {files.map((f, i) => (
            <li key={`${f.name}-${f.size}-${i}`} className="relative overflow-hidden rounded-2xl bg-cream">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={previews[i]} alt={`선택한 사진 ${i + 1}`} className="aspect-square w-full object-cover" />
              <button
                type="button"
                aria-label={`사진 ${i + 1} 빼기`}
                onClick={() => onChange(files.filter((_, j) => j !== i))}
                className="absolute right-1 top-1 flex h-11 w-11 items-center justify-center rounded-full bg-white/90 text-brand-deep"
              >
                <CloseIcon className="h-5 w-5" />
              </button>
            </li>
          ))}
        </ul>
      )}

      <div className="flex items-stretch gap-3">
      <label
        className={`flex min-h-[52px] flex-1 items-center justify-center gap-2 rounded-full bg-white text-base font-bold shadow-card focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-brand-dark ${
          full ? "pointer-events-none opacity-50" : "cursor-pointer text-brand"
        }`}
      >
        <PlusIcon className="h-5 w-5" />
        {full ? "더 이상 추가할 수 없습니다" : "사진 선택"}
        <input type="file" accept={ACCEPT} multiple disabled={full} onChange={add} className="sr-only" />
      </label>
      {action && <div className="flex-1">{action}</div>}
      </div>

      {error && (
        <div className="mt-3">
          <Message tone="error">{error}</Message>
        </div>
      )}
    </div>
  );
}
