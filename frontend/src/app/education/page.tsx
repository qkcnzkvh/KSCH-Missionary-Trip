"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useState } from "react";
import { PlusIcon } from "@/components/Icons";
import { Card, Message, Skeleton } from "@/components/ui";
import { api } from "@/lib/api";
import { useCached } from "@/lib/cache";
import { useAuth } from "@/lib/auth";
import { photoUrl, type EducationCategory, type EducationSummary } from "@/lib/education";
import { relativeDay } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";

export default function EducationPage() {
  usePageTitle("오늘의 선교");
  const { user } = useAuth();
  // 목록과 분류를 동시에 받고, 상세 화면과 같은 캐시를 씁니다 (상세에서 돌아와도 다시 받지 않음)
  const { data: items, error: e1 } = useCached("/education", () => api<EducationSummary[]>("/education"));
  const { data: cats, error: e2 } = useCached("/education/tags", () => api<EducationCategory[]>("/education/tags"));
  const [open, setOpen] = useState<Set<string>>(new Set());
  const error = (e1 ?? e2)?.message ?? null;

  const toggle = (key: string) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  // 분류(태그)마다 한 묶음. 분류가 없거나 지워진 분류의 자료는 "분류 없음"에 모읍니다.
  const sections = (() => {
    if (!items || !cats) return null;
    const names = new Set(cats.map((c) => c.name));
    const out = cats.map((c) => ({ key: `t:${c.name}`, name: c.name, posts: items.filter((p) => p.tag === c.name) }));
    const rest = items.filter((p) => !p.tag || !names.has(p.tag));
    if (rest.length > 0) out.push({ key: "none", name: "분류 없음", posts: rest });
    return out;
  })();

  return (
    <div>
      <div className="flex items-center justify-between pt-2">
        <h1 className="text-2xl font-bold">오늘의 선교</h1>
        {isStaff(user) && (
          <Link
            href="/admin/education/new"
            className="flex min-h-11 items-center gap-1 rounded-full bg-brand pl-3 pr-4 text-sm font-bold text-white"
          >
            <PlusIcon className="h-5 w-5" />새 자료
          </Link>
        )}
      </div>

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}
      {(items === undefined || cats === undefined) && !error && (
        <div className="mt-5 space-y-3" role="status">
          <span className="sr-only">불러오는 중</span>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-14 rounded-card" />
          ))}
        </div>
      )}
      {items && cats && items.length === 0 && cats.length === 0 && (
        <Card className="mt-5 py-10 text-center text-sm text-taupe">등록된 글이 없습니다.</Card>
      )}

      <div className="mt-5 space-y-3">
        {sections?.map((sec, si) => {
          const isOpen = open.has(sec.key);
          const panelId = `edu-${sec.key.replace(/[^a-zA-Z0-9]/g, "")}-${sec.name.length}`;
          return (
            <section key={sec.key} className="overflow-hidden rounded-card bg-white shadow-card">
              <button
                type="button"
                onClick={() => toggle(sec.key)}
                aria-expanded={isOpen}
                aria-controls={panelId}
                className="flex min-h-14 w-full items-center justify-between gap-3 px-4 py-3 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand"
              >
                <span className="min-w-0 flex-1 break-words text-base font-bold">{sec.name}</span>
                <span className="flex shrink-0 items-center gap-2 text-sm text-taupe">
                  {sec.posts.length}개
                  <span aria-hidden className={`inline-block transition-transform ${isOpen ? "rotate-180" : ""}`}>
                    ▾
                  </span>
                </span>
              </button>
              {isOpen && (
                <div id={panelId} className="border-t border-sand p-3">
                  {sec.posts.length === 0 ? (
                    <p className="py-4 text-center text-sm text-taupe">아직 올라온 자료가 없어요.</p>
                  ) : (
                    <ul className="grid grid-cols-2 gap-3">
                      {sec.posts.map((p, pi) => (
                        <li key={p.id}>
                          <Link href={`/education/${p.id}`} className="block overflow-hidden rounded-card bg-cream">
                            {p.cover_photo_id && (
                              // eslint-disable-next-line @next/next/no-img-element
                              <img
                                src={photoUrl(p.cover_photo_id, 400)}
                                alt=""
                                width={400}
                                height={300}
                                loading={si === 0 && pi < 2 ? "eager" : "lazy"}
                                fetchPriority={si === 0 && pi < 2 ? "high" : undefined}
                                className="aspect-[4/3] w-full bg-cream object-cover"
                              />
                            )}
                            <div className="p-3">
                              <div className="line-clamp-2 min-h-12 text-base font-bold leading-snug">{p.title}</div>
                              <div className="mt-1 text-sm text-taupe">
                                사진 {p.photo_count}장 · {relativeDay(p.created_at)}
                              </div>
                            </div>
                          </Link>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
