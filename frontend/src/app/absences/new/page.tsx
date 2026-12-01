"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button, Chip, Message, TextArea } from "@/components/ui";
import { REASON_MAX } from "@/lib/absences";
import { api, post } from "@/lib/api";
import { formatMeetingDate } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import type { Meeting } from "@/lib/meetings";

export default function NewAbsencePage() {
  usePageTitle("불참 사유 제출");
  const router = useRouter();
  const [date, setDate] = useState("");
  const [reason, setReason] = useState("");
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    // 모임 상세에서 넘어오면 ?date= 로 날짜가 미리 선택됩니다.
    const preset = new URLSearchParams(window.location.search).get("date");
    if (preset) setDate(preset);
    api<Meeting[]>("/meetings?scope=upcoming&limit=6")
      .then(setMeetings)
      .catch(() => setMeetings([]));
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!date) {
      setError("불참하는 모임 날짜를 골라 주세요.");
      return;
    }
    setBusy(true);
    try {
      await post("/absences", { absence_date: date, reason });
      router.replace("/absences");
    } catch (err) {
      setError(err instanceof Error ? err.message : "제출하지 못했습니다. 잠시 후 다시 시도해 주세요.");
      setBusy(false);
    }
  }

  // 모임이 있는 날짜는 같은 날 중복 없이 한 번만 보여줍니다.
  const meetingDates = Array.from(new Map(meetings.map((m) => [m.date, m])).values());

  return (
    <div>
      {/* 뒤로 가기는 상단 바 왼쪽(알림 버튼과 같은 줄)의 화살표 버튼입니다 */}
      <h1 className="pt-2 text-2xl font-bold">불참 사유 제출</h1>

      <form onSubmit={submit} className="mt-5 space-y-5">
        {meetingDates.length > 0 && (
          <div>
            <div className="mb-2 text-sm font-bold">예정된 모임에서 고르기</div>
            <div className="-mx-5 flex gap-2 overflow-x-auto px-5 pb-1">
              {meetingDates.map((m) => (
                <Chip key={m.id} active={date === m.date} onClick={() => setDate(m.date)}>
                  {formatMeetingDate(m.date)}
                </Chip>
              ))}
            </div>
          </div>
        )}

        {date && (
          <p className="text-base font-semibold" aria-live="polite">
            불참 날짜: {formatMeetingDate(date)}
          </p>
        )}

        <div>
          <TextArea
            label="불참 사유"
            name="reason"
            required
            rows={6}
            maxLength={REASON_MAX}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="예: 가족 행사로 참석이 어렵습니다."
          />
          <div className="mt-1.5 text-right text-sm text-taupe tabular-nums">
            {reason.length} / {REASON_MAX}
          </div>
        </div>

        {error && <Message tone="error">{error}</Message>}
        <Button type="submit" busy={busy}>
          제출하기
        </Button>
      </form>
    </div>
  );
}
