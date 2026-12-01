"use client";

import { ROLE_LABEL } from "@/lib/roles";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Badge, Card, Chip, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { useQueryState } from "@/lib/hooks";
import { formatDateTime, formatPhone } from "@/lib/format";
import type { EducationDetail } from "@/lib/education";
import type { NoticeReads } from "@/lib/notices";

const TABS = [
  { key: "all", label: "전체" },
  { key: "unread", label: "미확인" },
  { key: "read", label: "확인" },
] as const;

export default function EducationChecksPage() {
  const { id } = useParams<{ id: string }>();
  const [notice, setNotice] = useState<EducationDetail | null>(null);
  const [reads, setReads] = useState<NoticeReads | null>(null);
  const [tabRaw, setTab] = useQueryState("tab", "all"); // 주소에 보관: 새로고침·공유해도 유지
  const tab = TABS.some((t) => t.key === tabRaw) ? (tabRaw as (typeof TABS)[number]["key"]) : "all";
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api<EducationDetail>(`/education/${id}`), api<NoticeReads>(`/admin/education/${id}/checks`)])
      .then(([n, r]) => {
        setNotice(n);
        setReads(r);
      })
      .catch((e) => setError(e.message));
  }, [id]);

  if (error) return <div className="pt-4"><Message tone="error">{error}</Message></div>;
  if (!reads || !notice) return <LoadingText />;

  const members = reads.members.filter((m) =>
    tab === "all" ? true : tab === "read" ? m.read_at : !m.read_at,
  );
  const pct = reads.total ? Math.round((reads.read_count / reads.total) * 100) : 0;

  return (
    <div>
      <Link href={`/education/${id}`} className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
        ← 오늘의 선교로 돌아가기
      </Link>
      <h1 className="mt-3 text-xl font-bold leading-snug break-words">{notice.title}</h1>

      <Card className="mt-4">
        <div className="flex items-end justify-between">
          <div className="text-sm font-semibold text-taupe">확인 현황</div>
          <div className="text-xl font-bold">
            {reads.read_count} <span className="text-sm font-semibold text-taupe">/ {reads.total}명</span>
          </div>
        </div>
        <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-cream">
          <div className="h-full rounded-full bg-brand" style={{ width: `${pct}%` }} />
        </div>
      </Card>

      <div className="mt-4 flex gap-2">
        {TABS.map((t) => (
          <Chip key={t.key} active={tab === t.key} onClick={() => setTab(t.key)}>
            {t.label}
          </Chip>
        ))}
      </div>

      <Card className="mt-4 divide-y divide-sand/30 py-1">
        {members.map((m) => (
          <div key={m.id} className="flex items-center justify-between gap-3 py-3">
            <div className="min-w-0">
              <div className="truncate text-base font-bold">
                {m.name} {m.role !== "member" && <span className="text-sm font-semibold text-taupe">({ROLE_LABEL[m.role]})</span>}
              </div>
              <div className="truncate text-sm text-taupe">{m.phone ? formatPhone(m.phone) : ""}</div>
            </div>
            {m.read_at ? (
              <div className="shrink-0 text-right">
                <Badge tone="brand">확인</Badge>
                <div className="mt-1 text-sm text-taupe">{formatDateTime(m.read_at)}</div>
              </div>
            ) : (
              <Badge tone="rose">미확인</Badge>
            )}
          </div>
        ))}
        {members.length === 0 && <p className="py-8 text-center text-sm text-taupe">해당하는 회원이 없습니다.</p>}
      </Card>
    </div>
  );
}
