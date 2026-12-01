"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CheckIcon } from "@/components/Icons";
import PhotoViewer from "@/components/PhotoViewer";
import { Button, Card, LoadingText, Message } from "@/components/ui";
import { api, del, put } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { photoUrl, type EducationDetail } from "@/lib/education";
import { formatDateTime } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";

export default function EducationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [post, setPost] = useState<EducationDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [viewer, setViewer] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  usePageTitle(post?.title ?? "교육 사진");

  useEffect(() => {
    api<EducationDetail>(`/education/${id}`)
      .then(setPost)
      .catch((e) => setError(e.message));
  }, [id]);

  async function check() {
    setBusy(true);
    setError(null);
    try {
      await put(`/education/${id}/check`, {});
      setPost((p) => (p ? { ...p, is_checked: true } : p));
    } catch (e) {
      setError(e instanceof Error ? e.message : "확인 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!confirm("이 교육 자료를 삭제할까요? 사진과 확인 기록이 모두 삭제되며 되돌릴 수 없습니다.")) return;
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
          ← 교육 사진으로
        </Link>
      </div>
    ) : (
      <LoadingText />
    );
  }

  return (
    <div>
      <Link href="/education" className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
        ← 교육 사진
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

      <div className="sticky bottom-[4.5rem] z-[5] mt-5 space-y-2 md:bottom-4">
        {error && <Message tone="error">{error}</Message>}
        {post.is_checked ? (
          <div className="flex min-h-[52px] items-center justify-center gap-2 rounded-full bg-brand/10 text-base font-bold text-brand">
            <CheckIcon className="h-5 w-5" />
            확인 완료
          </div>
        ) : (
          <Button type="button" onClick={check} busy={busy}>
            다 확인했어요
          </Button>
        )}
      </div>

      {isStaff(user) && (
        <div className="mt-6 space-y-3">
          <Link href={`/admin/education/${post.id}/checks`} className="block">
            <Button type="button" variant="ghost">
              확인 현황 보기
            </Button>
          </Link>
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
