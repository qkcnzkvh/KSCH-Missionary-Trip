"use client";

import { toYmd } from "@/lib/format";

const DAYS = ["일", "월", "화", "수", "목", "금", "토"];

// 이번 주 날짜를 가로로 보여주는 스트립. 오늘은 진하게, 모임이 있는 날은 "모임"이라고 표시하고
// 모임이 있는 날을 누르면 onSelectMeeting 이 호출됩니다.
export default function WeekStrip({
  meetingByDate = {},
  onSelectMeeting,
}: {
  meetingByDate?: Record<string, number>; // "YYYY-MM-DD" -> 모임 id
  onSelectMeeting?: (meetingId: number) => void;
}) {
  const today = new Date();
  const week = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - today.getDay() + i);
    return d;
  });

  return (
    <div className="flex justify-between gap-1.5">
      {week.map((d) => {
        const ymd = toYmd(d);
        const isToday = d.toDateString() === today.toDateString();
        const meetingId = meetingByDate[ymd];
        const label = `${d.getMonth() + 1}월 ${d.getDate()}일 ${DAYS[d.getDay()]}요일${isToday ? ", 오늘" : ""}${meetingId ? ", 모임 있음" : ""}`;
        return (
          <button
            key={ymd}
            type="button"
            aria-label={label}
            disabled={!meetingId}
            onClick={() => meetingId && onSelectMeeting?.(meetingId)}
            className={`flex min-h-[72px] flex-1 flex-col items-center justify-center gap-0.5 rounded-2xl ${
              isToday ? "bg-brand text-white" : "bg-white text-brand-deep shadow-card"
            }`}
          >
            <span className={`text-sm font-semibold ${isToday ? "text-white" : "text-taupe"}`}>{DAYS[d.getDay()]}</span>
            <span className="text-base font-bold tabular-nums">{d.getDate()}</span>
            <span aria-hidden="true" className={`text-[13px] font-bold leading-4 ${meetingId ? (isToday ? "text-white" : "text-brand") : "text-transparent"}`}>
              모임
            </span>
          </button>
        );
      })}
    </div>
  );
}
