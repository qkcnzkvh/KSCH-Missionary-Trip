"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { ClockIcon, PinIcon, PlaceIcon, PlusIcon } from "@/components/Icons";
import MonthCalendar from "@/components/MonthCalendar";
import { Badge, Card, ListRow, SectionTitle, Skeleton, SkeletonList } from "@/components/ui";
import { api } from "@/lib/api";
import { setCached, useCached } from "@/lib/cache";
import { useAuth } from "@/lib/auth";
import { dDay, formatMeetingDate, formatMeetingTime, relativeDay } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import type { Meeting } from "@/lib/meetings";
import type { NoticeSummary } from "@/lib/notices";
import { isStaff } from "@/lib/roles";

// 홈 = 다음 모임 → 달력(날짜를 누르면 그 날짜의 모임) → 공지사항
type Home = { notices: NoticeSummary[]; upcoming: Meeting[]; past: Meeting[]; unread_count: number };

export default function HomePage() {
  usePageTitle("홈");
  const { user } = useAuth();
  const [selected, setSelected] = useState<string | null>(null);

  // 최근 공지·예정 모임·지난 모임(달력에 표시, 출석부·사유 확인용)·안 읽은 공지 수를 요청 한 번으로 받습니다.
  const { data: home } = useCached("/home", async () => {
    const h = await api<Home>("/home");
    setCached("/notices/unread-count", { count: h.unread_count }); // 상단 벨 배지도 같은 응답으로 갱신
    return h;
  });
  const notices = home?.notices ?? null;
  const upcoming = home?.upcoming ?? null;
  const past = useMemo(() => home?.past ?? [], [home]);

  const marked = useMemo(() => new Set([...(upcoming ?? []), ...past].map((m) => m.date)), [upcoming, past]);
  // 날짜를 눌렀을 때만 그 날짜의 모임을 보여줍니다.
  const onSelected = useMemo(
    () => (selected ? [...past, ...(upcoming ?? [])].filter((m) => m.date === selected).sort((a, b) => a.start_time.localeCompare(b.start_time)) : []),
    [upcoming, past, selected],
  );

  const next = upcoming?.[0];
  const d = next ? dDay(next.date) : null;

  return (
    <div>
      {/* 1. 다음 모임 */}
      {upcoming === null ? (
        <Skeleton className="mt-2 h-[132px] rounded-card" />
      ) : next ? (
        <Link href={`/meetings/${next.id}`} className="mt-2 block">
          <Card tone="brand">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold">다음 모임</span>
              {d && <span className="rounded-full bg-white px-2.5 py-1 text-[13px] font-bold text-brand">{d}</span>}
            </div>
            <div className="mt-2 text-xl font-bold">{next.title}</div>
            <div className="mt-2 flex items-center gap-2 text-sm">
              <ClockIcon className="h-4 w-4 shrink-0" />
              {formatMeetingDate(next.date)} {formatMeetingTime(next.start_time)}
            </div>
            {next.location && (
              <div className="mt-1 flex items-center gap-2 text-sm">
                <PlaceIcon className="h-4 w-4 shrink-0" />
                {next.location}
              </div>
            )}
          </Card>
        </Link>
      ) : (
        <Card className="mt-2 py-8 text-center text-sm text-taupe">예정된 모임이 없습니다.</Card>
      )}

      {/* 2. 달력 */}
      <div className="mb-3 mt-7 flex items-center justify-between">
        <h2 className="text-lg font-bold">모임 일정</h2>
        {isStaff(user) && (
          <Link
            href="/admin/meetings/new"
            className="flex min-h-11 items-center gap-1 rounded-full bg-brand pl-3 pr-4 text-sm font-bold text-white"
          >
            <PlusIcon className="h-5 w-5" />새 모임
          </Link>
        )}
      </div>
      <Card>
        <MonthCalendar markedDates={marked} selected={selected} onSelect={setSelected} />
      </Card>

      {onSelected.length > 0 && (
        <Card className="mt-3 divide-y divide-sand/30 py-1">
          {onSelected.map((m) => {
            const dd = dDay(m.date);
            return (
              <ListRow
                key={m.id}
                href={`/meetings/${m.id}`}
                title={m.title}
                sub={`${formatMeetingDate(m.date)} ${formatMeetingTime(m.start_time)}${m.location ? ` · ${m.location}` : ""}`}
                right={dd && <Badge tone={dd === "오늘" ? "rose" : "brand"}>{dd}</Badge>}
              />
            );
          })}
        </Card>
      )}
      {upcoming && !selected && (
        <p className="py-3 text-center text-sm text-taupe">
          {upcoming.length > 0 ? "모임이 있는 날짜를 누르면 모임이 나옵니다." : ""}
        </p>
      )}

      {/* 3. 공지사항 */}
      <SectionTitle title="공지사항" href="/notices" />
      {notices === null ? (
        <SkeletonList rows={3} />
      ) : notices.length === 0 ? (
        <Card className="py-8 text-center text-sm text-taupe">등록된 공지사항이 없습니다.</Card>
      ) : (
        <Card className="divide-y divide-sand/30 py-1">
          {notices.map((n) => (
            <ListRow
              key={n.id}
              href={`/notices/${n.id}`}
              title={n.title}
              leading={n.is_pinned ? <PinIcon className="h-5 w-5 shrink-0 text-rose" /> : undefined}
              sub={`${n.is_pinned ? "고정 · " : ""}${n.author_name ?? "관리자"} · ${relativeDay(n.created_at)}`}
              right={n.is_read ? <Badge tone="muted">확인함</Badge> : <Badge tone="rose">NEW</Badge>}
            />
          ))}
        </Card>
      )}
    </div>
  );
}
