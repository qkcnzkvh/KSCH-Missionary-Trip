"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ClockIcon, PlaceIcon } from "@/components/Icons";
import { Badge, Button, Card, ListRow, LoadingText, Message } from "@/components/ui";
import { api, del } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dDay, formatMeetingDate, formatMeetingTime } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import type { Meeting } from "@/lib/meetings";

export default function MeetingDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [error, setError] = useState<string | null>(null);
  usePageTitle(meeting?.title ?? "모임");

  useEffect(() => {
    api<Meeting>(`/meetings/${id}`)
      .then(setMeeting)
      .catch((e) => setError(e.message));
  }, [id]);

  async function remove() {
    if (!confirm("이 모임을 삭제할까요? 출석 기록도 함께 삭제되며 되돌릴 수 없습니다.")) return;
    try {
      await del(`/meetings/${id}`);
      router.replace("/");
    } catch (e) {
      setError(e instanceof Error ? e.message : "삭제 실패");
    }
  }

  if (error) {
    return (
      <div className="pt-4">
        <Message tone="error">{error}</Message>
        <Link href="/" className="mt-4 inline-flex min-h-11 items-center text-sm font-bold text-brand">
          ← 홈으로
        </Link>
      </div>
    );
  }
  if (!meeting) return <LoadingText />;

  const d = dDay(meeting.date);

  return (
    <div>
      <Link href="/" className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
        ← 홈
      </Link>

      <div className="mt-2 flex items-center gap-2">{d && <Badge tone={d === "오늘" ? "rose" : "brand"}>{d}</Badge>}</div>
      <h1 className="mt-2 text-[24px] font-bold leading-snug break-words">{meeting.title}</h1>

      <Card className="mt-5 space-y-3">
        <div className="flex items-center gap-3">
          <ClockIcon className="h-5 w-5 shrink-0 text-brand" />
          <span className="text-base font-semibold">
            {formatMeetingDate(meeting.date)} {formatMeetingTime(meeting.start_time)}
          </span>
        </div>
        {meeting.location && (
          <div className="flex items-center gap-3">
            <PlaceIcon className="h-5 w-5 shrink-0 text-brand" />
            <span className="text-base font-semibold">{meeting.location}</span>
          </div>
        )}
        {meeting.description && (
          <p className="max-w-[65ch] whitespace-pre-wrap break-words border-t border-sand/40 pt-3 text-base leading-relaxed">
            {meeting.description}
          </p>
        )}
      </Card>

      <Card className="mt-3 py-1">
        <ListRow href={`/meetings/${meeting.id}/book`} title="출석부" sub="이 날짜의 출석 현황과 불참 사유" />
      </Card>

      {d && (
        <div className="mt-3">
          <Link href={`/absences/new?date=${meeting.date}`} className="block">
            <Button type="button" variant="ghost">
              모임 불참 사유 제출
            </Button>
          </Link>
        </div>
      )}

      {isStaff(user) && (
        <div className="mt-6 space-y-3">
          <Link href={`/admin/meetings/${meeting.id}/attendance`} className="block">
            <Button type="button">출석 체크하기</Button>
          </Link>
          <div className="flex gap-3">
            <Link href={`/admin/meetings/${meeting.id}/edit`} className="flex-1">
              <Button type="button" variant="ghost">
                수정
              </Button>
            </Link>
            <div className="flex-1">
              <Button type="button" variant="danger" onClick={remove}>
                삭제
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
