"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useState } from "react";
import { PinIcon, PlusIcon } from "@/components/Icons";
import SortableNotices from "@/components/SortableNotices";
import { Badge, Card, ListRow, Message, SkeletonList } from "@/components/ui";
import { api, put } from "@/lib/api";
import { useCached } from "@/lib/cache";
import { useAuth } from "@/lib/auth";
import { usePageTitle } from "@/lib/hooks";
import { relativeDay } from "@/lib/format";
import type { NoticeSummary } from "@/lib/notices";

export default function NoticesPage() {
  usePageTitle("공지사항");
  const { user } = useAuth();
  const { data: items, error: loadError, reload, mutate } = useCached("/notices", () => api<NoticeSummary[]>("/notices"));
  const [actionError, setActionError] = useState<string | null>(null);
  const error = actionError ?? loadError?.message ?? null;
  const [saving, setSaving] = useState(false);
  const setError = setActionError;

  // 끌어서 놓으면 화면을 먼저 바꾸고 서버에 저장합니다. 실패하면 원래 순서로 되돌립니다.
  async function reorder(next: NoticeSummary[]) {
    const before = items;
    mutate(next);
    setError(null);
    setSaving(true);
    try {
      await put("/admin/notices/order", { ids: next.map((n) => n.id) });
      reload(); // 서버에 저장된 최종 순서를 다시 받아 옵니다 (put 성공 시 캐시는 이미 오래됨 처리)
    } catch (e) {
      if (before) mutate(before);
      setError(e instanceof Error ? e.message : "순서를 저장하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setSaving(false);
    }
  }

  const row = (n: NoticeSummary) => (
    <ListRow
      key={n.id}
      href={`/notices/${n.id}`}
      title={n.title}
      leading={n.is_pinned ? <PinIcon className="h-5 w-5 shrink-0 text-rose" /> : undefined}
      sub={`${n.is_pinned ? "고정 · " : ""}${n.author_name ?? "관리자"} · ${relativeDay(n.created_at)}`}
      right={n.is_read ? <Badge tone="muted">확인함</Badge> : <Badge tone="rose">NEW</Badge>}
    />
  );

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

      {items === undefined && !error && (
        <div className="mt-5">
          <SkeletonList rows={5} />
        </div>
      )}

      {items && items.length === 0 && (
        <Card className="mt-5 py-10 text-center text-sm text-taupe">등록된 공지사항이 없습니다.</Card>
      )}

      {saving && (
        <p className="mt-2 text-sm text-taupe" aria-live="polite">
          순서를 저장하는 중…
        </p>
      )}

      {items && items.length > 0 && (
        <>
          {isStaff(user) && items.length > 1 ? (
            <SortableNotices items={items} onReorder={reorder} renderRow={row} />
          ) : (
            <Card className="mt-5 divide-y divide-sand/30 py-1">{items.map(row)}</Card>
          )}
        </>
      )}
    </div>
  );
}
