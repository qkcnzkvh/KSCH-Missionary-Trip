"use client";

import { useState } from "react";
import { Button, Field, Message, TextArea } from "@/components/ui";
import { toYmd } from "@/lib/format";

export type MeetingFormValue = {
  title: string;
  date: string;
  start_time: string;
  location: string;
  description: string;
};

// 모임 등록/수정 공용 폼
export default function MeetingForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial?: MeetingFormValue;
  submitLabel: string;
  onSubmit: (v: MeetingFormValue) => Promise<void>;
}) {
  const [v, setV] = useState<MeetingFormValue>(
    initial ?? { title: "주일 선교팀 모임", date: toYmd(new Date()), start_time: "14:00", location: "유년부실", description: "" },
  );
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof MeetingFormValue) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setV({ ...v, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await onSubmit({ ...v, start_time: v.start_time.slice(0, 5) });
    } catch (err) {
      setError(err instanceof Error ? err.message : "저장에 실패했습니다.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="모임 이름" name="title" required maxLength={100} value={v.title} onChange={set("title")} />
      <div className="grid grid-cols-2 gap-3">
        <Field label="날짜" name="date" type="date" required value={v.date} onChange={set("date")} />
        <Field label="시작 시간" name="start_time" type="time" required value={v.start_time.slice(0, 5)} onChange={set("start_time")} />
      </div>
      <Field label="장소 (선택)" name="location" maxLength={100} value={v.location} onChange={set("location")} placeholder="예: 교육관 2층" />
      <TextArea label="안내 (선택)" name="description" rows={5} maxLength={2000} value={v.description} onChange={set("description")} />
      {error && <Message tone="error">{error}</Message>}
      <Button type="submit" busy={busy}>
        {submitLabel}
      </Button>
    </form>
  );
}
