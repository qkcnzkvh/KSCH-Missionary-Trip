"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PlusIcon } from "@/components/Icons";
import { Badge, Card, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { photoUrl, type EducationSummary } from "@/lib/education";
import { relativeDay } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";

export default function EducationPage() {
  usePageTitle("교육 사진");
  const { user } = useAuth();
  const [items, setItems] = useState<EducationSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<EducationSummary[]>("/education")
      .then(setItems)
      .catch((e) => setError(e.message));
  }, []);

  const pending = items?.filter((i) => !i.is_checked).length ?? 0;

  return (
    <div>
      <div className="flex items-center justify-between pt-2">
        <h1 className="text-2xl font-bold">교육 사진</h1>
        {isStaff(user) && (
          <Link
            href="/admin/education/new"
            className="flex min-h-11 items-center gap-1 rounded-full bg-brand pl-3 pr-4 text-sm font-bold text-white"
          >
            <PlusIcon className="h-5 w-5" />새 자료
          </Link>
        )}
      </div>
      {items && items.length > 0 && (
        <p className="mt-1 text-sm text-taupe">
          {pending > 0 ? `아직 확인하지 않은 자료가 ${pending}개 있어요.` : "모든 자료를 확인했어요."}
        </p>
      )}

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}
      {items === null && !error && <LoadingText />}
      {items && items.length === 0 && (
        <Card className="mt-5 py-10 text-center text-sm text-taupe">등록된 교육 자료가 없습니다.</Card>
      )}

      <ul className="mt-5 grid grid-cols-2 gap-3">
        {items?.map((p) => (
          <li key={p.id}>
            <Link href={`/education/${p.id}`} className="block overflow-hidden rounded-card bg-white shadow-card">
              {p.cover_photo_id && (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={photoUrl(p.cover_photo_id)}
                  alt=""
                  width={400}
                  height={300}
                  loading="lazy"
                  className="aspect-[4/3] w-full bg-cream object-cover"
                />
              )}
              <div className="p-3">
                <div className="line-clamp-2 min-h-12 text-base font-bold leading-snug">{p.title}</div>
                <div className="mt-1 text-sm text-taupe">
                  사진 {p.photo_count}장 · {relativeDay(p.created_at)}
                </div>
                <div className="mt-2">
                  <Badge tone={p.is_checked ? "brand" : "rose"}>{p.is_checked ? "확인 완료" : "확인 전"}</Badge>
                </div>
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
