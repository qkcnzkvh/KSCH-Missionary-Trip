"use client";

import { useCallback, useEffect, useState } from "react";
import Modal from "@/components/Modal";
import { Card, ListRow, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { formatMeetingDate, formatPhone } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { attendanceRate, STATUS_LABEL, type AbsenceDay, type AttendanceSummary } from "@/lib/meetings";

export default function AttendanceSummaryPage() {
  usePageTitle("출석 현황");
  const [data, setData] = useState<AttendanceSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  // 결석 횟수를 누르면 어느 날 결석했는지 보여 주는 창
  const [picked, setPicked] = useState<{ id: number; name: string } | null>(null);
  const [days, setDays] = useState<AbsenceDay[] | null>(null);
  const [daysError, setDaysError] = useState<string | null>(null);
  const closeModal = useCallback(() => setPicked(null), []);

  function openAbsences(id: number, name: string) {
    setPicked({ id, name });
    setDays(null);
    setDaysError(null);
    api<AbsenceDay[]>(`/attendance/summary/${id}/absences`)
      .then(setDays)
      .catch((e) => setDaysError(e instanceof Error ? e.message : "불러오지 못했습니다."));
  }

  useEffect(() => {
    api<AttendanceSummary>("/attendance/summary")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="pt-4"><Message tone="error">{error}</Message></div>;
  if (!data) return <LoadingText />;

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">출석 현황</h1>
      <p className="mt-1 text-sm text-taupe">오늘까지 열린 모임 {data.total_meetings}번 기준입니다. 지난 모임에서 출석 기록이 없으면 결석으로 계산하고, 출석률에도 반영됩니다. (오늘 모임은 출석 체크 전까지 미기록)</p>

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
                ).map(([label, n]) =>
                  label === STATUS_LABEL.absent && n > 0 ? (
                    // 결석은 눌러서 어느 날 결석했는지 볼 수 있습니다
                    <button
                      key={label}
                      type="button"
                      onClick={() => openAbsences(m.user_id, m.name)}
                      aria-label={`${m.name} 결석 ${n}번, 눌러서 날짜 보기`}
                      className="min-h-11 rounded-2xl bg-rose/10 py-1 text-center"
                    >
                      <span className="block text-lg font-bold tabular-nums text-rose">{n}</span>
                      <span className="block text-sm font-semibold text-rose underline underline-offset-2">{label}</span>
                    </button>
                  ) : (
                    <div key={label}>
                      <dd className="text-lg font-bold tabular-nums">{n}</dd>
                      <dt className="text-sm text-taupe">{label}</dt>
                    </div>
                  ),
                )}
              </dl>
            </Card>
          );
        })}
        {data.members.length === 0 && <Card className="py-10 text-center text-sm text-taupe">활성 회원이 없습니다.</Card>}
      </div>

      <Modal open={picked !== null} title={picked ? `${picked.name} 결석한 날` : ""} onClose={closeModal}>
        {daysError && <p className="py-4 text-sm text-rose">{daysError}</p>}
        {!daysError && days === null && <p className="py-4 text-sm text-taupe">불러오는 중…</p>}
        {days && days.length === 0 && <p className="py-4 text-sm text-taupe">결석한 날이 없습니다.</p>}
        {days && days.length > 0 && (
          <ul className="divide-y divide-sand/60">
            {days.map((d) => (
              <li key={`${d.date}-${d.title}`} className="py-3">
                <div className="text-base font-bold">{formatMeetingDate(d.date)}</div>
                <div className="text-sm text-taupe">{d.title}</div>
                <div className="mt-1 text-base">{d.reason ? `사유: ${d.reason}` : <span className="text-taupe">사유 없음</span>}</div>
              </li>
            ))}
          </ul>
        )}
      </Modal>
    </div>
  );
}
