"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ActionButton, Badge, Card, Chip, LoadingText, Message, openPicker } from "@/components/ui";
import { ABSENCE_LABEL, type AdminAbsence } from "@/lib/absences";
import { api, patch, post } from "@/lib/api";
import { formatDateTime, formatMeetingDate, formatPhone } from "@/lib/format";
import { usePageTitle, useQueryState } from "@/lib/hooks";

const FILTERS = [
  { key: "submitted", label: "확인 대기" },
  { key: "confirmed", label: "확인됨" },
  { key: "all", label: "전체" },
] as const;

export default function AdminAbsencesPage() {
  usePageTitle("불참 확인");
  const [filterRaw, setFilter] = useQueryState("status", "submitted"); // 주소에 보관
  const filter = FILTERS.some((f) => f.key === filterRaw) ? filterRaw : "submitted";
  const [date, setDate] = useQueryState("date", ""); // 특정 날짜만 보기 (주소에 보관)
  const dateOk = /^\d{4}-\d{2}-\d{2}$/.test(date) ? date : "";
  const [items, setItems] = useState<AdminAbsence[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  // 이번에 열었을 때 새로 들어온 Notion 사유: 보고 있는 동안은 표시를 유지하고, 서버에는 '봤다'고 알립니다 (내 정보의 알림이 꺼짐).
  const [newIds, setNewIds] = useState<Set<number>>(new Set());
  const seenSent = useRef<Set<number>>(new Set());

  // 필터를 바꾸면 이전 요청의 응답이 늦게 도착해 덮어쓸 수 있으므로, 가장 최근 요청의 결과만 반영합니다.
  const latest = useRef(0);
  const load = useCallback(async () => {
    const mine = ++latest.current;
    try {
      const data = await api<AdminAbsence[]>(`/admin/absences?status_filter=${filter}${dateOk ? `&date=${dateOk}` : ""}`);
      if (mine !== latest.current) return;
      setItems(data);
      setError(null);
      const fresh = data.filter((a) => a.notion_new).map((a) => a.id);
      if (fresh.length > 0) {
        setNewIds((prev) => new Set([...prev, ...fresh]));
        const todo = fresh.filter((id) => !seenSent.current.has(id));
        todo.forEach((id) => seenSent.current.add(id));
        if (todo.length > 0) post("/admin/absences/notion-seen", { ids: todo }).catch(() => todo.forEach((id) => seenSent.current.delete(id)));
      }
    } catch (e) {
      if (mine !== latest.current) return;
      setError(e instanceof Error ? e.message : "불러오지 못했습니다.");
    }
  }, [filter, dateOk]);

  useEffect(() => {
    setItems(null);
    load();
  }, [load]);

  // 같은 날짜끼리 묶기 (서버가 날짜순으로 보내 줍니다)
  const groups = useMemo(() => {
    const map = new Map<string, AdminAbsence[]>();
    for (const a of items ?? []) map.set(a.absence_date, [...(map.get(a.absence_date) ?? []), a]);
    return [...map.entries()];
  }, [items]);

  async function confirmDate(day: string, n: number) {
    if (!confirm(`${formatMeetingDate(day)} 불참 ${n}건을 모두 확인 처리할까요?`)) return;
    try {
      await post("/admin/absences/confirm-date", { date: day });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "확인 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    }
  }

  async function confirmAbsence(id: number) {
    try {
      await patch(`/admin/absences/${id}/confirm`, {});
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "확인 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    }
  }

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">불참 확인</h1>

      <div className="-mx-5 mt-4 flex gap-2 overflow-x-auto px-5 pb-1">
        {FILTERS.map((f) => (
          <Chip key={f.key} active={filter === f.key} onClick={() => setFilter(f.key)}>
            {f.label}
          </Chip>
        ))}
      </div>

      <div className="mt-3">
        <div className="mb-1 flex items-center justify-between gap-2">
          <label htmlFor="absence-date" className="text-sm font-bold text-taupe">
            날짜로 보기
          </label>
          {dateOk && (
            <button type="button" onClick={() => setDate("")} className="min-h-11 px-2 text-sm font-semibold text-brand">
              전체 날짜 보기
            </button>
          )}
        </div>
        {/* 휴대폰 브라우저의 기본 날짜 칸은 폭이 제멋대로라 화면 밖으로 나가므로, 기본 모양을 없애고 폭을 직접 정합니다 */}
        <div className="relative w-full overflow-hidden">
          <input
            id="absence-date"
            type="date"
            value={dateOk}
            onChange={(e) => setDate(e.target.value)}
            onClick={openPicker}
            className={`block min-h-[56px] w-full min-w-0 max-w-full cursor-pointer appearance-none rounded-2xl border border-taupe/50 bg-white px-4 py-3.5 text-left text-lg [&::-webkit-date-and-time-value]:min-w-0 [&::-webkit-date-and-time-value]:text-left ${dateOk ? "" : "[&::-webkit-datetime-edit]:opacity-0"}`}
          />
          {!dateOk && (
            <span aria-hidden className="pointer-events-none absolute inset-y-0 left-4 flex items-center text-lg text-hint">
              날짜를 선택하세요
            </span>
          )}
        </div>
      </div>

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}

      {newIds.size > 0 && (
        <div className="mt-4">
          <Message tone="success">Notion에서 새로 들어오거나 고쳐진 불참 사유가 {newIds.size}건 있습니다. 표시된 카드를 확인해 주세요.</Message>
        </div>
      )}

      {items === null && !error && <LoadingText />}
      {items && items.length === 0 && (
        <Card className="mt-4 py-10 text-center text-sm text-taupe">
          {filter === "submitted" ? "확인할 불참 사유가 없습니다." : "해당하는 불참 사유가 없습니다."}
        </Card>
      )}

      <div className="mt-2 space-y-6">
        {groups.map(([day, list]) => {
          const pending = list.filter((x) => x.status === "submitted").length;
          return (
            <section key={day} aria-label={`${formatMeetingDate(day)} 불참`}>
              <div className="mb-2 mt-4 flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <h2 className="text-lg font-bold">{formatMeetingDate(day)}</h2>
                  <div className="truncate text-sm text-taupe">
                    {list[0].meeting_title ? `${list[0].meeting_title} · ` : ""}총 {list.length}건{pending > 0 ? ` · 대기 ${pending}건` : ""}
                  </div>
                </div>
                {pending > 0 && (
                  <ActionButton onClick={() => confirmDate(day, pending)}>이 날짜 모두 확인</ActionButton>
                )}
              </div>
              <div className="space-y-3">
                {list.map((a) => (
<Card key={a.id}>
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate text-base font-bold">{a.user_name}</div>
                        <div className="text-sm text-taupe">{a.user_phone ? formatPhone(a.user_phone) : ""}</div>
                      </div>
                      <span className="flex shrink-0 items-center gap-1.5">
                        {newIds.has(a.id) && <Badge tone="brand">새 알림</Badge>}
                        {a.from_notion && <Badge tone="muted">Notion</Badge>}
                        <Badge tone={a.status === "confirmed" ? "brand" : "rose"}>{ABSENCE_LABEL[a.status]}</Badge>
                      </span>
                    </div>
        
                    <p className="mt-3 max-w-[65ch] whitespace-pre-wrap break-words text-base leading-relaxed">{a.reason}</p>
        
                    <div className="mt-3 flex items-center justify-between gap-3">
                      <span className="text-sm text-taupe">
                        {a.status === "confirmed" && a.confirmed_at
                          ? `${formatDateTime(a.confirmed_at)} 확인`
                          : `${formatDateTime(a.created_at)} 제출`}
                      </span>
                      {a.status === "submitted" && (
                        <ActionButton primary onClick={() => confirmAbsence(a.id)}>
                          확인 완료
                        </ActionButton>
                      )}
                    </div>
                  </Card>
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
