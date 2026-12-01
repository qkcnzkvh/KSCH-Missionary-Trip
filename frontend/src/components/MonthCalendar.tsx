"use client";

import { useState } from "react";
import { ChevronRightIcon } from "@/components/Icons";
import { toYmd } from "@/lib/format";

const DAYS = ["일", "월", "화", "수", "목", "금", "토"];

// 월간 달력. 모임이 있는 날은 숫자 아래에 "모임"이라고 표시하고, 모임이 있는 날만 누를 수 있습니다.
export default function MonthCalendar({
  markedDates,
  selected,
  onSelect,
}: {
  markedDates: Set<string>; // "YYYY-MM-DD"
  selected: string | null;
  onSelect: (ymd: string | null) => void;
}) {
  const now = new Date();
  const todayYmd = toYmd(now);
  const [cursor, setCursor] = useState({ year: now.getFullYear(), month: now.getMonth() });

  const first = new Date(cursor.year, cursor.month, 1);
  const daysInMonth = new Date(cursor.year, cursor.month + 1, 0).getDate();
  const cells: (number | null)[] = [
    ...Array.from({ length: first.getDay() }, () => null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ];

  const move = (delta: number) => {
    const d = new Date(cursor.year, cursor.month + delta, 1);
    setCursor({ year: d.getFullYear(), month: d.getMonth() });
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => move(-1)}
          aria-label="이전 달"
          className="flex h-11 w-11 items-center justify-center rounded-full bg-cream text-brand-deep"
        >
          <ChevronRightIcon className="h-5 w-5 rotate-180" />
        </button>
        <h2 aria-live="polite" className="text-lg font-bold tabular-nums">
          {cursor.year}년 {cursor.month + 1}월
        </h2>
        <button
          type="button"
          onClick={() => move(1)}
          aria-label="다음 달"
          className="flex h-11 w-11 items-center justify-center rounded-full bg-cream text-brand-deep"
        >
          <ChevronRightIcon className="h-5 w-5" />
        </button>
      </div>

      <div className="mt-3 grid grid-cols-7 text-center text-sm font-semibold text-taupe">
        {DAYS.map((d) => (
          <div key={d} className="py-1">
            {d}
          </div>
        ))}
      </div>

      <div className="grid grid-cols-7 gap-y-1">
        {cells.map((day, i) => {
          if (day === null) return <div key={`b${i}`} />;
          const ymd = toYmd(new Date(cursor.year, cursor.month, day));
          const marked = markedDates.has(ymd);
          const isToday = ymd === todayYmd;
          const isSelected = ymd === selected;
          const label = `${cursor.month + 1}월 ${day}일${isToday ? ", 오늘" : ""}${marked ? ", 모임 있음" : ""}`;
          return (
            <button
              key={ymd}
              type="button"
              aria-label={label}
              aria-pressed={marked ? isSelected : undefined}
              disabled={!marked}
              onClick={() => onSelect(isSelected ? null : ymd)}
              className={`mx-auto flex h-14 w-12 flex-col items-center justify-center rounded-2xl text-base tabular-nums ${
                isSelected
                  ? "bg-brand font-bold text-white"
                  : isToday
                    ? "font-bold text-brand-deep ring-2 ring-inset ring-brand"
                    : marked
                      ? "font-bold text-brand-deep"
                      : "text-taupe"
              }`}
            >
              {day}
              <span aria-hidden="true" className={`text-[13px] font-bold leading-4 ${marked ? (isSelected ? "text-white" : "text-brand") : "text-transparent"}`}>
                모임
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
