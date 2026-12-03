"use client";

import { useState } from "react";
import { Message } from "@/components/ui";
import { api, upload } from "@/lib/api";
import { ACCEPT, MAX_PHOTO_MB } from "@/lib/education";
import { CUTS_PER_UPLOAD, cutUrl, MAX_CUTS, type MinistryCut, type MinistryDetail } from "@/lib/ministries";

const ALLOWED = ACCEPT.split(",");

// 이미 등록한 사역의 스토리보드 컷 이미지 관리. 추가·삭제·순서 변경은 누르는 즉시 저장됩니다.
export default function CutsEditor({
  ministryId,
  cuts,
  onChange,
}: {
  ministryId: number | string;
  cuts: MinistryCut[];
  onChange: (cuts: MinistryCut[]) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const base = `/ministries/${ministryId}`;

  async function run(job: () => Promise<MinistryDetail>) {
    setError(null);
    setBusy(true);
    try {
      onChange((await job()).cuts);
    } catch (e) {
      setError(e instanceof Error ? e.message : "처리하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setBusy(false);
    }
  }

  function move(i: number, d: -1 | 1) {
    const ids = cuts.map((c) => c.id);
    [ids[i], ids[i + d]] = [ids[i + d], ids[i]];
    run(() => api<MinistryDetail>(`${base}/cuts/order`, { method: "PUT", body: JSON.stringify({ ids }) }));
  }

  function remove(c: MinistryCut, i: number) {
    if (!confirm(`컷 ${i + 1}을(를) 삭제할까요? 되돌릴 수 없습니다.`)) return;
    run(() => api<MinistryDetail>(`${base}/cuts/${c.id}`, { method: "DELETE" }));
  }

  async function add(e: React.ChangeEvent<HTMLInputElement>) {
    const picked = Array.from(e.target.files ?? []);
    e.target.value = "";
    if (picked.length === 0) return;
    const bad = picked.find((f) => !ALLOWED.includes(f.type) || f.size > MAX_PHOTO_MB * 1024 * 1024);
    if (bad) return setError(`'${bad.name}' 은(는) JPEG, PNG, WebP 이고 ${MAX_PHOTO_MB}MB 이하여야 합니다.`);
    if (cuts.length + picked.length > MAX_CUTS) return setError(`컷 이미지는 ${MAX_CUTS}장까지 올릴 수 있습니다.`);
    run(async () => {
      let last: MinistryDetail | null = null;
      for (let i = 0; i < picked.length; i += CUTS_PER_UPLOAD) {
        const form = new FormData();
        picked.slice(i, i + CUTS_PER_UPLOAD).forEach((f) => form.append("files", f));
        last = await upload<MinistryDetail>(`${base}/cuts`, form);
      }
      return last as MinistryDetail;
    });
  }

  return (
    <div>
      <div className="mb-1.5 text-sm font-bold">
        스토리보드 컷 이미지 <span className="font-semibold text-taupe">({cuts.length}/{MAX_CUTS}장)</span>
      </div>
      <p className="mb-3 text-sm text-taupe">
        컷을 올리면 이 사역에 들어갔을 때 스토리보드가 먼저 나옵니다. 추가·삭제·순서 변경은 누르는 즉시 저장됩니다.
      </p>

      {cuts.length > 0 && (
        <ul className="mb-3 space-y-2">
          {cuts.map((c, i) => (
            <li key={c.id} className="flex items-center gap-3 rounded-2xl bg-white p-2 shadow-card">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={cutUrl(c.id)} alt={`컷 ${i + 1}`} className="h-16 w-20 shrink-0 rounded-lg bg-cream object-contain" />
              <span className="min-w-0 flex-1 text-sm font-bold">컷 {i + 1}</span>
              <button
                type="button"
                disabled={busy || i === 0}
                onClick={() => move(i, -1)}
                aria-label={`컷 ${i + 1} 위로`}
                className="min-h-11 min-w-11 rounded-full bg-cream text-base font-bold disabled:opacity-30"
              >
                ↑
              </button>
              <button
                type="button"
                disabled={busy || i === cuts.length - 1}
                onClick={() => move(i, 1)}
                aria-label={`컷 ${i + 1} 아래로`}
                className="min-h-11 min-w-11 rounded-full bg-cream text-base font-bold disabled:opacity-30"
              >
                ↓
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => remove(c, i)}
                className="min-h-11 rounded-full bg-rose/10 px-3 text-sm font-bold text-rose disabled:opacity-30"
              >
                삭제
              </button>
            </li>
          ))}
        </ul>
      )}

      <label
        className={`flex min-h-[52px] w-full cursor-pointer items-center justify-center rounded-full bg-white text-base font-bold text-brand shadow-card ${
          busy || cuts.length >= MAX_CUTS ? "pointer-events-none opacity-50" : ""
        }`}
      >
        {busy ? "처리 중…" : "컷 이미지 추가"}
        <input type="file" accept={ACCEPT} multiple className="sr-only" onChange={add} disabled={busy || cuts.length >= MAX_CUTS} />
      </label>
      {error && (
        <div className="mt-3">
          <Message tone="error">{error}</Message>
        </div>
      )}
    </div>
  );
}
