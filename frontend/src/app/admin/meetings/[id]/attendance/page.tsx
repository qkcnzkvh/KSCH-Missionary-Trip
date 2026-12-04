"use client";

import { ROLE_LABEL } from "@/lib/roles";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { Button, Card, LoadingText, Message } from "@/components/ui";
import { api, put } from "@/lib/api";
import { formatMeetingDate, formatMeetingTime, formatPhone } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { STATUS_LABEL, STATUSES, type AttendanceStatus, type Roster } from "@/lib/meetings";

type Draft = Record<number, AttendanceStatus | null>;

// 선택된 상태의 색. 글자 라벨이 항상 함께 있어 색만으로 구분하지 않습니다.
const ACTIVE: Record<AttendanceStatus, string> = {
  present: "bg-brand text-white",
  late: "bg-taupe text-white",
  absent: "bg-rose text-white",
};

export default function AttendanceCheckPage() {
  const { id } = useParams<{ id: string }>();
  const [roster, setRoster] = useState<Roster | null>(null);
  const [draft, setDraft] = useState<Draft>({});
  const [msg, setMsg] = useState<{ tone: "error" | "success"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  usePageTitle(roster ? `${roster.meeting.title} 출석 체크` : "출석 체크");

  const load = (r: Roster) => {
    setRoster(r);
    setDraft(Object.fromEntries(r.entries.map((e) => [e.user_id, e.status])));
  };

  useEffect(() => {
    api<Roster>(`/meetings/${id}/attendance`)
      .then(load)
      .catch((e) => setMsg({ tone: "error", text: e.message }));
  }, [id]);

  // 서버에 저장된 값과 다른 회원만 골라냅니다.
  const changed = useMemo(
    () => (roster ? roster.entries.filter((e) => (draft[e.user_id] ?? null) !== e.status) : []),
    [roster, draft],
  );
  const dirty = changed.length > 0;

  // 저장하지 않고 페이지를 떠나려 하면 경고
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const counts = useMemo(() => {
    const c = { present: 0, late: 0, absent: 0, none: 0 };
    for (const e of roster?.entries ?? []) {
      const s = draft[e.user_id] ?? null;
      if (s) c[s] += 1;
      else c.none += 1;
    }
    return c;
  }, [roster, draft]);

  function pick(userId: number, s: AttendanceStatus) {
    setMsg(null);
    // 선택된 버튼을 다시 누르면 '미기록'으로 되돌립니다.
    setDraft((d) => ({ ...d, [userId]: d[userId] === s ? null : s }));
  }

  function allPresent() {
    setMsg(null);
    setDraft((d) => {
      const next = { ...d };
      for (const e of roster?.entries ?? []) if (!next[e.user_id]) next[e.user_id] = "present";
      return next;
    });
  }

  async function save() {
    setBusy(true);
    setMsg(null);
    try {
      const r = await put<Roster>(`/meetings/${id}/attendance`, {
        records: changed.map((e) => ({ user_id: e.user_id, status: draft[e.user_id] ?? null })),
      });
      load(r);
      setMsg({ tone: "success", text: "출석이 저장되었습니다." });
    } catch (e) {
      setMsg({ tone: "error", text: e instanceof Error ? e.message : "저장에 실패했습니다. 잠시 후 다시 시도해 주세요." });
    } finally {
      setBusy(false);
    }
  }

  if (!roster) return msg ? <div className="pt-4"><Message tone={msg.tone}>{msg.text}</Message></div> : <LoadingText />;

  const m = roster.meeting;

  return (
    <div>
      <Link href={`/meetings/${id}`} className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
        ← 모임으로 돌아가기
      </Link>
      <h1 className="mt-1 text-xl font-bold leading-snug break-words">{m.title}</h1>
      <p className="mt-1 text-sm text-taupe">
        {formatMeetingDate(m.date)} {formatMeetingTime(m.start_time)}
      </p>

      <Card className="mt-4">
        <dl className="grid grid-cols-4 divide-x divide-sand/40 text-center">
          {(
            [
              ["present", "출석"],
              ["late", "지각"],
              ["absent", "결석"],
              ["none", "미기록"],
            ] as const
          ).map(([k, label]) => (
            <div key={k}>
              <dd className="text-2xl font-bold tabular-nums">{counts[k]}</dd>
              <dt className="text-sm text-taupe">{label}</dt>
            </div>
          ))}
        </dl>
      </Card>

      <div className="mt-4 flex items-center justify-between gap-3">
        <p className="text-sm text-taupe">선택한 상태를 다시 누르면 미기록으로 돌아갑니다. 지난 모임에서 미기록으로 남은 팀원은 출석 체크를 저장하지 않았어도 사유 없는 결석으로 집계되어 출석률에 반영됩니다.</p>
        <button
          type="button"
          onClick={allPresent}
          className="min-h-11 shrink-0 rounded-full bg-white px-4 text-sm font-bold text-brand shadow-card"
        >
          미기록 모두 출석
        </button>
      </div>

      <div className="mt-3 space-y-3">
        {roster.entries.map((e) => {
          const cur = draft[e.user_id] ?? null;
          return (
            <Card key={e.user_id}>
              <div className="flex items-baseline justify-between gap-2">
                <div className="min-w-0 truncate text-base font-bold">
                  {e.name} {e.role !== "member" && <span className="text-sm font-semibold text-taupe">({ROLE_LABEL[e.role]})</span>}
                </div>
                <div className="shrink-0 text-sm text-taupe">{e.phone ? formatPhone(e.phone) : ""}</div>
              </div>
              <div role="group" aria-label={`${e.name} 출석 상태`} className="mt-3 grid grid-cols-3 gap-2">
                {STATUSES.map((s) => (
                  <button
                    key={s}
                    type="button"
                    aria-pressed={cur === s}
                    onClick={() => pick(e.user_id, s)}
                    className={`min-h-11 rounded-full text-base font-bold ${cur === s ? ACTIVE[s] : "bg-cream text-brand-deep"}`}
                  >
                    {STATUS_LABEL[s]}
                  </button>
                ))}
              </div>
            </Card>
          );
        })}
        {roster.entries.length === 0 && (
          <Card className="py-10 text-center text-sm text-taupe">출석을 체크할 활성 회원이 없습니다.</Card>
        )}
      </div>

      {/* 저장 버튼은 목록이 길어도 화면 아래에 항상 보이도록 고정 */}
      <div className="sticky bottom-[4.5rem] z-[5] mt-5 space-y-2 md:bottom-4">
        {msg && <Message tone={msg.tone}>{msg.text}</Message>}
        <Button type="button" onClick={save} busy={busy} disabled={!dirty}>
          {dirty ? `${changed.length}명 변경 저장` : "변경 사항 없음"}
        </Button>
      </div>
    </div>
  );
}
