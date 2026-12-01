"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { ChevronRightIcon } from "@/components/Icons";
import { Badge, Card, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { formatMeetingDate } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { STATUS_LABEL, STATUS_TONE, type AttendanceStatus } from "@/lib/meetings";

type Book = {
  meeting: { id: number; title: string; date: string };
  rows: { user_id: number; name: string; status: AttendanceStatus | null; reason: string | null }[];
  prev: { id: number; title: string; date: string } | null;
  next: { id: number; title: string; date: string } | null;
};

// 한 모임(날짜)의 출석부 명단. 로그인한 모든 팀원이 볼 수 있습니다.
export default function MeetingBookPage() {
  const { id } = useParams<{ id: string }>();
  const [book, setBook] = useState<Book | null>(null);
  const [error, setError] = useState<string | null>(null);
  usePageTitle(book ? `${formatMeetingDate(book.meeting.date)} 출석부` : "출석부");

  useEffect(() => {
    setBook(null);
    setError(null);
    api<Book>(`/attendance/meeting/${id}`)
      .then(setBook)
      .catch((e) => setError(e.message));
  }, [id]);

  const counts = useMemo(() => {
    const c = { present: 0, late: 0, absent: 0, none: 0 };
    for (const r of book?.rows ?? []) c[r.status ?? "none"]++;
    return c;
  }, [book]);

  const back = (
    <Link href={`/meetings/${id}`} className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
      ← 모임으로
    </Link>
  );

  if (error) {
    return (
      <div>
        {back}
        <Message tone="error">{error}</Message>
      </div>
    );
  }
  if (!book) return <LoadingText />;

  return (
    <div>
      {back}
      <h1 className="mt-1 text-2xl font-bold">출석부</h1>

      {/* 날짜 이동: 이전 모임 · 현재 모임 · 다음 모임 */}
      <nav aria-label="모임 날짜 이동" className="mt-3 flex items-center justify-between gap-2">
        {book.prev ? (
          <Link
            href={`/meetings/${book.prev.id}/book`}
            aria-label={`이전 모임 ${formatMeetingDate(book.prev.date)}`}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-white text-brand-deep shadow-card"
          >
            <ChevronRightIcon className="h-5 w-5 rotate-180" />
          </Link>
        ) : (
          <span className="h-11 w-11 shrink-0" aria-hidden="true" />
        )}
        <div className="min-w-0 text-center">
          <div aria-live="polite" className="text-lg font-bold">{formatMeetingDate(book.meeting.date)}</div>
          <div className="truncate text-sm text-taupe">{book.meeting.title}</div>
        </div>
        {book.next ? (
          <Link
            href={`/meetings/${book.next.id}/book`}
            aria-label={`다음 모임 ${formatMeetingDate(book.next.date)}`}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-white text-brand-deep shadow-card"
          >
            <ChevronRightIcon className="h-5 w-5" />
          </Link>
        ) : (
          <span className="h-11 w-11 shrink-0" aria-hidden="true" />
        )}
      </nav>

      <Card className="mt-5">
        <dl className="grid grid-cols-4 divide-x divide-sand/40 text-center">
          {(
            [
              ["출석", counts.present],
              ["지각", counts.late],
              ["결석", counts.absent],
              ["미기록", counts.none],
            ] as const
          ).map(([label, n]) => (
            <div key={label}>
              <dd className="text-2xl font-bold tabular-nums">{n}</dd>
              <dt className="text-sm text-taupe">{label}</dt>
            </div>
          ))}
        </dl>
      </Card>

      <Card className="mt-3 divide-y divide-sand/30 py-1">
        {book.rows.map((r) => (
          <div key={r.user_id} className="px-1 py-3">
            <div className="flex items-center justify-between gap-3">
              <span className="min-w-0 truncate text-base font-bold">{r.name}</span>
              {r.status ? <Badge tone={STATUS_TONE[r.status]}>{STATUS_LABEL[r.status]}</Badge> : <Badge tone="muted">기록 없음</Badge>}
            </div>
            {r.reason && <p className="mt-1 break-words text-sm text-taupe">사유: {r.reason}</p>}
          </div>
        ))}
        {book.rows.length === 0 && <p className="py-8 text-center text-sm text-taupe">명단이 없습니다.</p>}
      </Card>
    </div>
  );
}
