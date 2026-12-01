"use client";

import { useEffect, useState } from "react";
import { Badge, ActionButton, Card, LoadingText, Message, PrimaryButton } from "@/components/ui";
import { ABSENCE_LABEL, type Absence } from "@/lib/absences";
import { api, del } from "@/lib/api";
import { formatDateTime, formatMeetingDate } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";

export default function AbsencesPage() {
  usePageTitle("불참 사유");
  const [items, setItems] = useState<Absence[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () =>
    api<Absence[]>("/absences/me")
      .then(setItems)
      .catch((e) => setError(e.message));

  useEffect(() => {
    load();
  }, []);

  async function cancel(a: Absence) {
    if (!confirm(`${formatMeetingDate(a.absence_date)} 불참 제출을 취소할까요?`)) return;
    try {
      await del(`/absences/${a.id}`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "취소하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    }
  }

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">불참 사유</h1>
      <p className="mt-1 text-sm text-taupe">참석하지 못하는 날짜와 사유를 미리 알려 주세요.</p>

      <div className="mt-5">
        <PrimaryButton href="/absences/new">불참 사유 제출하기</PrimaryButton>
      </div>

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}

      <h2 className="mb-3 mt-7 text-lg font-bold">내 제출 내역</h2>
      {items === null && !error && <LoadingText />}
      {items && items.length === 0 && (
        <Card className="py-10 text-center text-sm text-taupe">제출한 불참 사유가 없습니다.</Card>
      )}
      <div className="space-y-3">
        {items?.map((a) => (
          <Card key={a.id}>
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="text-base font-bold">{formatMeetingDate(a.absence_date)}</div>
                {a.meeting_title && <div className="truncate text-sm text-taupe">{a.meeting_title}</div>}
              </div>
              <Badge tone={a.status === "confirmed" ? "brand" : "muted"}>{ABSENCE_LABEL[a.status]}</Badge>
            </div>
            <p className="mt-3 max-w-[65ch] whitespace-pre-wrap break-words text-base leading-relaxed">{a.reason}</p>
            <div className="mt-3 flex items-center justify-between gap-3">
              <span className="text-sm text-taupe">
                {a.status === "confirmed" && a.confirmed_at
                  ? `${formatDateTime(a.confirmed_at)} 확인`
                  : `${formatDateTime(a.created_at)} 제출`}
              </span>
              {a.status === "submitted" && (
                <ActionButton danger onClick={() => cancel(a)}>
                  제출 취소
                </ActionButton>
              )}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
