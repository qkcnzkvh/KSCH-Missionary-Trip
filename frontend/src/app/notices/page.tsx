"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PinIcon, PlusIcon } from "@/components/Icons";
import { Badge, Card, ListRow, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePageTitle } from "@/lib/hooks";
import { relativeDay } from "@/lib/format";
import type { NoticeSummary } from "@/lib/notices";

export default function NoticesPage() {
  usePageTitle("공지사항");
  const { user } = useAuth();
  const [items, setItems] = useState<NoticeSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<NoticeSummary[]>("/notices")
      .then(setItems)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div>
      <div className="flex items-center justify-between pt-2">
        <h1 className="text-2xl font-bold">공지사항</h1>
        {isStaff(user) && (
          <Link
            href="/admin/notices/new"
            className="flex min-h-11 items-center gap-1 rounded-full bg-brand pl-3 pr-4 text-sm font-bold text-white"
          >
            <PlusIcon className="h-5 w-5" />새 공지
          </Link>
        )}
      </div>

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}

      {items === null && !error && <LoadingText />}

      {items && items.length === 0 && (
        <Card className="mt-5 py-10 text-center text-sm text-taupe">등록된 공지사항이 없습니다.</Card>
      )}

      {items && items.length > 0 && (
        <Card className="mt-5 divide-y divide-sand/30 py-1">
          {items.map((n) => (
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
