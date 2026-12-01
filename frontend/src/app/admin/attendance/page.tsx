"use client";

import { useEffect, useState } from "react";
import { Card, ListRow, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { formatPhone } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { attendanceRate, STATUS_LABEL, type AttendanceSummary } from "@/lib/meetings";

export default function AttendanceSummaryPage() {
  usePageTitle("출석 현황");
  const [data, setData] = useState<AttendanceSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<AttendanceSummary>("/admin/attendance/summary")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="pt-4"><Message tone="error">{error}</Message></div>;
  if (!data) return <LoadingText />;

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">출석 현황</h1>
      <p className="mt-1 text-sm text-taupe">오늘까지 열린 모임 {data.total_meetings}번 기준입니다.</p>

      <Card className="mt-4 py-1">
        <ListRow href="/attendance-book" title="출석부 보기" sub="모임별 출석표와 불참 사유" />
      </Card>

      <div className="mt-4 space-y-3">
        {data.members.map((m) => {
          const rate = attendanceRate(m.present, m.late, data.total_meetings);
          const unrecorded = Math.max(data.total_meetings - m.present - m.late - m.absent, 0);
          return (
            <Card key={m.user_id}>
              <div className="flex items-baseline justify-between gap-2">
                <div className="min-w-0 truncate text-base font-bold">{m.name}</div>
                <div className="shrink-0 text-sm text-taupe">{m.phone ? formatPhone(m.phone) : ""}</div>
              </div>

              <div className="mt-3 flex items-center gap-3">
                <div
                  role="progressbar"
                  aria-valuenow={rate}
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-label={`${m.name} 참석률`}
                  className="h-2.5 flex-1 overflow-hidden rounded-full bg-cream"
                >
                  <div className="h-full rounded-full bg-brand" style={{ width: `${rate}%` }} />
                </div>
                <div className="w-12 text-right text-base font-bold tabular-nums">{rate}%</div>
              </div>

              <dl className="mt-3 grid grid-cols-4 text-center">
                {(
                  [
                    [STATUS_LABEL.present, m.present],
                    [STATUS_LABEL.late, m.late],
                    [STATUS_LABEL.absent, m.absent],
                    ["미기록", unrecorded],
                  ] as const
                ).map(([label, n]) => (
                  <div key={label}>
                    <dd className="text-lg font-bold tabular-nums">{n}</dd>
                    <dt className="text-sm text-taupe">{label}</dt>
                  </div>
                ))}
              </dl>
            </Card>
          );
        })}
        {data.members.length === 0 && <Card className="py-10 text-center text-sm text-taupe">활성 회원이 없습니다.</Card>}
      </div>
    </div>
  );
}
