"use client";

import { useEffect, useRef, useState } from "react";
import { Card, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import { STATUS_LABEL, STATUS_TONE, type AttendanceStatus } from "@/lib/meetings";

type Book = {
  meetings: { id: number; title: string; date: string }[];
  rows: { user_id: number; name: string; cells: { status: AttendanceStatus | null; reason: string | null }[] }[];
};

// 색만으로 구분하지 않도록 글자(출/지/결)와 함께 표시합니다.
const SHORT: Record<AttendanceStatus, string> = { present: "출", late: "지", absent: "결" };
const CELL_STYLE: Record<AttendanceStatus, string> = {
  present: "bg-brand/15 text-brand-deep",
  late: "bg-sand/50 text-brand-deep",
  absent: "bg-rose/15 text-rose",
};

function md(date: string) {
  const [, m, d] = date.split("-");
  return `${Number(m)}/${Number(d)}`;
}

export default function AttendanceBookPage() {
  usePageTitle("출석부");
  const [book, setBook] = useState<Book | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [picked, setPicked] = useState<{ row: number; col: number } | null>(null);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api<Book>("/attendance/book")
      .then(setBook)
      .catch((e) => setError(e.message));
  }, []);

  // 최근 모임이 오른쪽 끝에 있으므로 처음에 오른쪽 끝으로 이동
  useEffect(() => {
    if (book && scroller.current) scroller.current.scrollLeft = scroller.current.scrollWidth;
  }, [book]);

  const sel = book && picked ? { row: book.rows[picked.row], meeting: book.meetings[picked.col], cell: book.rows[picked.row].cells[picked.col] } : null;

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">출석부</h1>
      <p className="mt-1 text-sm text-taupe">최근 모임의 출석 현황입니다. 칸을 누르면 사유를 볼 수 있어요.</p>

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}
      {!book && !error && <LoadingText />}
      {book && book.meetings.length === 0 && (
        <Card className="mt-5 py-10 text-center text-sm text-taupe">아직 열린 모임이 없습니다.</Card>
      )}

      {book && book.meetings.length > 0 && (
        <>
          <Card className="mt-5 overflow-hidden p-0">
            <div ref={scroller} className="overflow-x-auto">
              <table className="w-full border-collapse text-center">
                <caption className="sr-only">모임별 출석부</caption>
                <thead>
                  <tr>
                    <th scope="col" className="sticky left-0 z-10 min-w-24 bg-white px-3 py-3 text-left text-sm font-bold text-taupe">
                      이름
                    </th>
                    {book.meetings.map((m) => (
                      <th key={m.id} scope="col" className="min-w-14 px-1 py-3 text-sm font-bold tabular-nums text-taupe">
                        {md(m.date)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {book.rows.map((r, ri) => (
                    <tr key={r.user_id} className="border-t border-sand/30">
                      <th scope="row" className="sticky left-0 z-10 bg-white px-3 py-1 text-left text-base font-semibold">
                        <span className="block max-w-24 truncate">{r.name}</span>
                      </th>
                      {r.cells.map((c, ci) => {
                        const on = picked?.row === ri && picked.col === ci;
                        return (
                          <td key={ci} className="p-1">
                            <button
                              type="button"
                              onClick={() => setPicked(on ? null : { row: ri, col: ci })}
                              aria-pressed={on}
                              aria-label={`${r.name} ${md(book.meetings[ci].date)} ${c.status ? STATUS_LABEL[c.status] : "기록 없음"}${c.reason ? `, 사유 있음` : ""}`}
                              className={`relative mx-auto flex h-11 w-11 items-center justify-center rounded-xl text-base font-bold ${
                                c.status ? CELL_STYLE[c.status] : "text-hint"
                              } ${on ? "ring-2 ring-brand" : ""}`}
                            >
                              {c.status ? SHORT[c.status] : "–"}
                              {c.reason && <span aria-hidden="true" className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-brand" />}
                            </button>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <ul className="mt-3 grid grid-cols-2 gap-x-4 gap-y-0.5 text-sm text-taupe">
            <li>출 = 출석</li>
            <li>지 = 지각</li>
            <li>결 = 결석</li>
            <li>– = 출석 체크 전</li>
            <li className="col-span-2">점이 있으면 사유가 있어요</li>
          </ul>

          {sel && (
            <Card className="mt-4">
              <div className="text-sm font-semibold text-taupe">
                {sel.row.name} · {md(sel.meeting.date)} {sel.meeting.title}
              </div>
              <div className="mt-1 text-base font-bold">{sel.cell.status ? STATUS_LABEL[sel.cell.status] : "기록 없음"}</div>
              <div className="mt-2 text-base">{sel.cell.reason ? `사유: ${sel.cell.reason}` : "등록된 사유가 없습니다."}</div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
