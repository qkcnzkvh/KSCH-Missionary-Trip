"use client";

import { useState } from "react";
import { Button, Field, Message, TextArea } from "@/components/ui";

export type NoticeFormValue = { title: string; content: string; is_pinned: boolean };

// 공지 작성/수정 공용 폼
export default function NoticeForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial?: NoticeFormValue;
  submitLabel: string;
  onSubmit: (v: NoticeFormValue) => Promise<void>;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [content, setContent] = useState(initial?.content ?? "");
  const [pinned, setPinned] = useState(initial?.is_pinned ?? false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await onSubmit({ title, content, is_pinned: pinned });
    } catch (err) {
      setError(err instanceof Error ? err.message : "저장에 실패했습니다.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="제목" name="title" required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
      <TextArea label="내용" required rows={10} maxLength={10000} value={content} onChange={(e) => setContent(e.target.value)} />
      <label className="flex items-center gap-3 rounded-2xl bg-white px-4 py-3.5 shadow-card">
        <input type="checkbox" checked={pinned} onChange={(e) => setPinned(e.target.checked)} className="h-5 w-5 accent-[#895C37]" />
        <span className="text-sm font-bold">상단에 고정</span>
        <span className="text-sm text-taupe">목록 맨 위에 표시합니다.</span>
      </label>
      {error && <Message tone="error">{error}</Message>}
      <Button type="submit" busy={busy}>
        {submitLabel}
      </Button>
    </form>
  );
}
