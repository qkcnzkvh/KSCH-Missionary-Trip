"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PinIcon, PlusIcon } from "@/components/Icons";
import SortableNotices from "@/components/SortableNotices";
import { Badge, Card, ListRow, LoadingText, Message } from "@/components/ui";
import { api, put } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePageTitle } from "@/lib/hooks";
import { relativeDay } from "@/lib/format";
import type { NoticeSummary } from "@/lib/notices";

export default function NoticesPage() {
  usePageTitle("공지사항");
  const { user } = useAuth();
  const [items, setItems] = useState<NoticeSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sorting, setSorting] = useState(false); // 순서 변경 모드 (관리자)
  const [saving, setSaving] = useState(false);

  const load = () =>
    api<NoticeSummary[]>("/notices")
      .then(setItems)
      .catch((e) => setError(e.message));

  useEffect(() => {
    load();
  }, []);

  // 끌어서 놓으면 화면을 먼저 바꾸고 서버에 저장합니다. 실패하면 원래 순서로 되돌립니다.
  async function reorder(next: NoticeSummary[]) {
    const before = items;
    setItems(next);
    setError(null);
    setSaving(true);
    try {
      await put("/admin/notices/order", { ids: next.map((n) => n.id) });
      await load(); // 서버에 저장된 최종 순서를 다시 받아 옵니다
    } catch (e) {
      setItems(before);
      setError(e instanceof Error ? e.message : "순서를 저장하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setSaving(false);
    }
  }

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

      {isStaff(user) && items && items.length > 1 && (
        <div className="mt-2 flex items-center justify-between gap-3">
          <p className="text-sm text-taupe" aria-live="polite">
            {sorting ? (saving ? "순서를 저장하는 중…" : "손잡이(≡)를 끌어서 원하는 위치로 옮겨요.") : "\u00a0"}
          </p>
          <button
            type="button"
            onClick={() => setSorting((v) => !v)}
            aria-pressed={sorting}
            className="min-h-11 shrink-0 rounded-full bg-white px-4 text-sm font-bold text-brand shadow-card"
          >
            {sorting ? "완료" : "순서 변경"}
          </button>
        </div>
      )}

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}

      {items === null && !error && <LoadingText />}

      {items && items.length === 0 && (
        <Card className="mt-5 py-10 text-center text-sm text-taupe">등록된 공지사항이 없습니다.</Card>
      )}

      {items && items.length > 0 && sorting && <SortableNotices items={items} onReorder={reorder} />}

      {items && items.length > 0 && !sorting && (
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
