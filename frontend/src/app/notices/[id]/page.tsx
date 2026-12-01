"use client";

import { isStaff } from "@/lib/roles";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PinIcon } from "@/components/Icons";
import { Button, Card, LoadingText, Message } from "@/components/ui";
import { api, del, post } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePageTitle } from "@/lib/hooks";
import { formatDateTime } from "@/lib/format";
import { notifyNoticesChanged, type NoticeDetail } from "@/lib/notices";

export default function NoticeDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const [notice, setNotice] = useState<NoticeDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  usePageTitle(notice?.title ?? "공지사항");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const n = await api<NoticeDetail>(`/notices/${id}`);
        if (cancelled) return;
        setNotice(n);
        // 화면을 열면 확인 처리 (이미 읽은 공지는 건너뜀)
        if (!n.is_read) {
          await post(`/notices/${id}/read`);
          notifyNoticesChanged();
          if (!cancelled) setNotice({ ...n, is_read: true });
        }
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : "불러오기 실패");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id]);

  async function remove() {
    if (!confirm("이 공지를 삭제할까요? 확인 기록도 함께 삭제되며 되돌릴 수 없습니다.")) return;
    try {
      await del(`/notices/${id}`);
      notifyNoticesChanged();
      router.replace("/notices");
    } catch (e) {
      setError(e instanceof Error ? e.message : "삭제 실패");
    }
  }

  if (error) {
    return (
      <div className="pt-4">
        <Message tone="error">{error}</Message>
        <div className="mt-4">
          <Link href="/notices" className="inline-flex min-h-11 items-center text-sm font-bold text-brand">
            ← 목록으로
          </Link>
        </div>
      </div>
    );
  }
  if (!notice) return <LoadingText />;

  const edited = notice.updated_at !== notice.created_at;

  return (
    <div>
      <Link href="/notices" className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
        ← 공지사항
      </Link>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        {notice.is_pinned && (
          <span className="inline-flex items-center gap-1 rounded-full bg-rose/10 px-2.5 py-1 text-[13px] font-bold text-rose">
            <PinIcon className="h-4 w-4" />
            고정
          </span>
        )}
      </div>
      <h1 className="mt-2 text-[24px] font-bold leading-snug break-words">{notice.title}</h1>
      <div className="mt-2 text-sm text-taupe">
        {notice.author_name ?? "관리자"} · {formatDateTime(notice.created_at)}
        {edited && " (수정됨)"}
      </div>

      <Card className="mt-5">
        {/* 줄바꿈을 그대로 보여주고, HTML 로 해석하지 않습니다 */}
        <p className="max-w-[65ch] whitespace-pre-wrap break-words text-base leading-relaxed">{notice.content}</p>
      </Card>

      {isStaff(user) && (
        <div className="mt-6 space-y-3">
          <Link href={`/admin/notices/${notice.id}/reads`}>
            <Button type="button" variant="ghost">
              확인 현황 보기
            </Button>
          </Link>
          <div className="flex gap-3">
            <Link href={`/admin/notices/${notice.id}/edit`} className="flex-1">
              <Button type="button">수정</Button>
            </Link>
            <div className="flex-1">
              <Button type="button" variant="danger" onClick={remove}>
                삭제
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
