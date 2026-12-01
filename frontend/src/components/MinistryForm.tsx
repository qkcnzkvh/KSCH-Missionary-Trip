"use client";

import { useState } from "react";
import { Button, Field, Message, TextArea } from "@/components/ui";

export type MinistryFormValue = { title: string; summary: string; description: string };

// 사역 등록/수정 공용 폼
export default function MinistryForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial?: MinistryFormValue;
  submitLabel: string;
  onSubmit: (v: MinistryFormValue) => Promise<void>;
}) {
  const [v, setV] = useState<MinistryFormValue>(initial ?? { title: "", summary: "", description: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof MinistryFormValue) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setV({ ...v, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await onSubmit(v);
    } catch (err) {
      setError(err instanceof Error ? err.message : "저장하지 못했습니다. 잠시 후 다시 시도해 주세요.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="사역 이름" name="title" required maxLength={100} value={v.title} onChange={set("title")} />
      <Field
        label="짧은 소개"
        name="summary"
        required
        maxLength={200}
        value={v.summary}
        onChange={set("summary")}
        hint="목록 카드에 보이는 한두 줄 소개입니다."
      />
      <TextArea label="상세 설명 (선택)" rows={10} maxLength={10000} value={v.description} onChange={set("description")} />
      {error && <Message tone="error">{error}</Message>}
      <Button type="submit" busy={busy}>
        {busy ? "저장 중…" : submitLabel}
      </Button>
    </form>
  );
}
