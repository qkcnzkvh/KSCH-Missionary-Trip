"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card, Message, SkeletonDetail } from "@/components/ui";
import { api, del } from "@/lib/api";
import { useCached } from "@/lib/cache";
import { useAuth } from "@/lib/auth";
import { usePageTitle } from "@/lib/hooks";
import type { MinistryDetail } from "@/lib/ministries";
import Storyboard from "@/components/Storyboard";
import { boardForMinistry } from "@/lib/storyboard";
import { isStaff } from "@/lib/roles";

export default function MinistryDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const { data: item, error: loadError } = useCached(`/ministries/${id}`, () => api<MinistryDetail>(`/ministries/${id}`));
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? loadError?.message ?? null;
  usePageTitle(item?.title ?? "사역");

  async function remove() {
    if (!confirm("이 사역을 삭제할까요? 되돌릴 수 없습니다.")) return;
    try {
      await del(`/ministries/${id}`);
      router.replace("/ministries");
    } catch (e) {
      setError(e instanceof Error ? e.message : "삭제하지 못했습니다.");
    }
  }

  if (!item) {
    return error ? (
      <div className="pt-4">
        <Message tone="error">{error}</Message>
        <Link href="/ministries" className="mt-4 inline-flex min-h-11 items-center text-sm font-bold text-brand">
          ← 사역 목록으로
        </Link>
      </div>
    ) : (
      <SkeletonDetail />
    );
  }

  const { board, hasScript } = boardForMinistry(item);

  return (
    <div>
      <h1 className="pt-2 text-heading font-bold leading-snug break-words">{item.title}</h1>
      <p className="mt-2 text-base text-taupe break-words">{item.summary}</p>

      {/* 스토리보드가 있는 사역은 설명보다 먼저 스토리보드를 보여 줍니다. */}
      {board && (
        <div className="mt-5">
          <Storyboard
            scenes={board.scenes}
            showSay={board.showSay}
            imageOnly={board.imageOnly}
            scriptHref={hasScript ? `/ministries/${item.id}/storyboard/script` : undefined}
          />
        </div>
      )}

      {/* 스토리보드가 있는 사역은 DB 에 적힌 상세 설명(대본 원문)을 화면에서 숨깁니다. 데이터는 지우지 않고, 관리자 수정 화면에서는 그대로 보입니다. */}
      {!board && (
        <Card className="mt-5">
          {item.description ? (
            <p className="max-w-[65ch] whitespace-pre-wrap break-words text-base leading-relaxed">{item.description}</p>
          ) : (
            <p className="text-sm text-taupe">아직 상세 설명이 없습니다.</p>
          )}
        </Card>
      )}

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}

      {isStaff(user) && (
        <div className="mt-6 flex gap-3">
          <Link href={`/admin/ministries/${item.id}/edit`} className="flex-1">
            <Button type="button" variant="ghost">
              수정
            </Button>
          </Link>
          <div className="flex-1">
            <Button type="button" variant="danger" onClick={remove}>
              삭제
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
