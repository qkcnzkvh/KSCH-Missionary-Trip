"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { ChevronRightIcon } from "@/components/Icons";
import PhotoViewer from "@/components/PhotoViewer";
import { Button, LoadingText, Message } from "@/components/ui";
import { api, del } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { photoUrl, type EducationCategory, type EducationDetail, type EducationSummary } from "@/lib/education";
import { formatDateTime } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";

export default function EducationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [post, setPost] = useState<EducationDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [viewer, setViewer] = useState<number | null>(null);
  const [all, setAll] = useState<EducationSummary[] | null>(null);
  const [cats, setCats] = useState<EducationCategory[] | null>(null);
  usePageTitle(post?.title ?? "오늘의 선교");

  // 같은 분류 안에서 이전·다음 자료로 넘어가기 위해 목록과 분류를 가져옵니다.
  useEffect(() => {
    api<EducationSummary[]>("/education").then(setAll).catch(() => setAll(null));
    api<EducationCategory[]>("/education/tags").then(setCats).catch(() => setCats(null));
  }, []);

  // 올린 순서(오래된 것 → 최근 것)로 늘어놓고, 같은 분류의 자료만 남깁니다. 분류가 없거나 지워진 자료는 '분류 없음'끼리.
  const nav = useMemo(() => {
    if (!post || !all || !cats) return null;
    const names = new Set(cats.map((c) => c.name));
    const key = (t: string | null) => (t && names.has(t) ? t : "");
    const group = all
      .filter((p) => key(p.tag) === key(post.tag))
      .sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id - b.id);
    const i = group.findIndex((p) => p.id === post.id);
    if (i < 0) return null;
    return { prev: group[i - 1] ?? null, next: group[i + 1] ?? null, pos: i + 1, total: group.length };
  }, [post, all, cats]);

  useEffect(() => {
    api<EducationDetail>(`/education/${id}`)
      .then(setPost)
      .catch((e) => setError(e.message));
  }, [id]);

  async function remove() {
    if (!confirm("이 글을 삭제할까요? 사진과 확인 기록이 모두 삭제되며 되돌릴 수 없습니다.")) return;
    try {
      await del(`/education/${id}`);
      router.replace("/education");
    } catch (e) {
      setError(e instanceof Error ? e.message : "삭제하지 못했습니다.");
    }
  }

  if (!post) {
    return error ? (
      <div className="pt-4">
        <Message tone="error">{error}</Message>
        <Link href="/education" className="mt-4 inline-flex min-h-11 items-center text-sm font-bold text-brand">
          ← 오늘의 선교로
        </Link>
      </div>
    ) : (
      <LoadingText />
    );
  }

  return (
    <div>
      <Link href="/education" className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
        ← 오늘의 선교
      </Link>
      <h1 className="mt-1 text-[24px] font-bold leading-snug break-words">{post.title}</h1>
      <div className="mt-1 text-sm text-taupe">{formatDateTime(post.created_at)}</div>
      {post.description && (
        <p className="mt-3 max-w-[65ch] whitespace-pre-wrap break-words text-base leading-relaxed">{post.description}</p>
      )}

      <ul className="mt-5 space-y-3">
        {post.photos.map((ph, i) => (
          <li key={ph.id}>
            <button
              type="button"
              onClick={() => setViewer(i)}
              aria-label={`사진 ${i + 1}/${post.photos.length} 크게 보기`}
              className="block w-full overflow-hidden rounded-card bg-white shadow-card"
            >
              {/* 가로·세로 크기를 미리 알려 사진이 로드되어도 화면이 밀리지 않게 합니다 */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={photoUrl(ph.id)}
                alt={`${post.title} ${i + 1}번째 사진`}
                width={ph.width}
                height={ph.height}
                loading={i === 0 ? "eager" : "lazy"}
                style={{ aspectRatio: `${ph.width} / ${ph.height}` }}
                className="h-auto w-full bg-cream"
              />
            </button>
          </li>
        ))}
      </ul>

      {error && (
        <div className="mt-5">
          <Message tone="error">{error}</Message>
        </div>
      )}

      {nav && nav.total > 1 && (
        <nav aria-label="같은 분류의 다른 자료" className="mt-6 flex items-center justify-between gap-3">
          {nav.prev ? (
            <Link
              href={`/education/${nav.prev.id}`}
              aria-label={`이전 자료: ${nav.prev.title}`}
              className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-white text-brand shadow-card"
            >
              <ChevronRightIcon className="h-6 w-6 rotate-180" />
            </Link>
          ) : (
            <span aria-hidden className="h-14 w-14 shrink-0 rounded-full bg-cream opacity-50" />
          )}
          <span className="min-w-0 truncate text-base font-bold text-taupe">
            {nav.pos} / {nav.total}
          </span>
          {nav.next ? (
            <Link
              href={`/education/${nav.next.id}`}
              aria-label={`다음 자료: ${nav.next.title}`}
              className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-white text-brand shadow-card"
            >
              <ChevronRightIcon className="h-6 w-6" />
            </Link>
          ) : (
            <span aria-hidden className="h-14 w-14 shrink-0 rounded-full bg-cream opacity-50" />
          )}
        </nav>
      )}

      {isStaff(user) && (
        <div className="mt-6 space-y-3">
          <div className="flex gap-3">
            <Link href={`/admin/education/${post.id}/edit`} className="flex-1">
              <Button type="button" variant="ghost">
                제목·사진 수정
              </Button>
            </Link>
            <div className="flex-1">
              <Button type="button" variant="danger" onClick={remove}>
                삭제
              </Button>
            </div>
          </div>
        </div>
      )}

      {viewer !== null && (
        <PhotoViewer
          photos={post.photos}
          index={viewer}
          title={post.title}
          onChange={setViewer}
          onClose={() => setViewer(null)}
        />
      )}
    </div>
  );
}
