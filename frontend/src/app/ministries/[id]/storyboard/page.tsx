"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Storyboard from "@/components/Storyboard";
import { LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import type { MinistryDetail } from "@/lib/ministries";
import { findStoryboard } from "@/lib/storyboard";

export default function MinistryStoryboardPage() {
  const { id } = useParams<{ id: string }>();
  const [item, setItem] = useState<MinistryDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const board = item ? findStoryboard(item.title) : null;
  usePageTitle(`${board?.name ?? "사역"} 스토리보드`);

  useEffect(() => {
    api<MinistryDetail>(`/ministries/${id}`)
      .then(setItem)
      .catch((e) => setError(e.message));
  }, [id]);

  const back = (
    <Link href={`/ministries/${id}`} className="inline-flex min-h-11 items-center text-sm font-bold text-brand">
      ← 사역으로 돌아가기
    </Link>
  );

  if (!item) {
    return error ? (
      <div className="pt-4">
        <Message tone="error">{error}</Message>
        {back}
      </div>
    ) : (
      <LoadingText />
    );
  }

  if (!board) {
    return (
      <div className="pt-4">
        <Message tone="error">이 사역에는 스토리보드가 없습니다.</Message>
        {back}
      </div>
    );
  }

  return (
    <div>
      {back}
      <h1 className="text-[22px] font-bold leading-snug break-words">{board.name} 스토리보드</h1>
      <p className="mb-4 mt-1 text-sm text-taupe">화살표를 누르거나 옆으로 밀어서 장면을 넘겨 보세요.</p>
      <Storyboard scenes={board.scenes} showSay={board.showSay} imageOnly={board.imageOnly} scriptHref={`/ministries/${id}/storyboard/script`} />
    </div>
  );
}
