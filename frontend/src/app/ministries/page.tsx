"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChevronRightIcon, PlusIcon } from "@/components/Icons";
import { Card, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePageTitle } from "@/lib/hooks";
import type { MinistrySummary } from "@/lib/ministries";
import { isStaff } from "@/lib/roles";

export default function MinistriesPage() {
  usePageTitle("사역");
  const { user } = useAuth();
  const [items, setItems] = useState<MinistrySummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<MinistrySummary[]>("/ministries")
      .then(setItems)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div>
      <div className="flex items-center justify-between pt-2">
        <h1 className="text-2xl font-bold">사역</h1>
        {isStaff(user) && (
          <Link
            href="/admin/ministries/new"
            className="flex min-h-11 items-center gap-1 rounded-full bg-brand pl-3 pr-4 text-sm font-bold text-white"
          >
            <PlusIcon className="h-5 w-5" />새 사역
          </Link>
        )}
      </div>
      <p className="mt-1 text-sm text-taupe">우리 팀이 함께하는 사역이에요. 카드를 누르면 자세한 내용을 볼 수 있어요.</p>

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}
      {items === null && !error && <LoadingText />}
      {items && items.length === 0 && (
        <Card className="mt-5 py-10 text-center text-sm text-taupe">등록된 사역이 없습니다.</Card>
      )}

      <ul className="mt-5 grid gap-3 md:grid-cols-2">
        {items?.map((m) => (
          <li key={m.id}>
            <Link
              href={`/ministries/${m.id}`}
              className="flex h-full items-center gap-3 rounded-card bg-white p-4 shadow-card active:bg-cream"
            >
              <div className="min-w-0 flex-1">
                <div className="text-lg font-bold leading-snug break-words">{m.title}</div>
                <p className="mt-1 line-clamp-3 break-words text-base text-taupe">{m.summary}</p>
              </div>
              <ChevronRightIcon className="h-5 w-5 shrink-0 text-taupe" />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
