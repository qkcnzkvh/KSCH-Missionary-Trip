"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Card, LoadingText, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import type { MinistryDetail } from "@/lib/ministries";
import { boardForMinistry, whoLabel, type Scene } from "@/lib/storyboard";

// 같은 번호·제목으로 나뉜 장면은 한 항목으로 묶어, 원래 대본 순서 그대로 이어서 보여 줍니다.
function groupByTitle(scenes: Scene[]) {
  const groups: { title: string; scenes: Scene[] }[] = [];
  for (const s of scenes) {
    const last = groups[groups.length - 1];
    if (last && last.title === s.title) last.scenes.push(s);
    else groups.push({ title: s.title, scenes: [s] });
  }
  return groups;
}

export default function MinistryScriptPage() {
  const { id } = useParams<{ id: string }>();
  const [item, setItem] = useState<MinistryDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { board, registered } = item ? boardForMinistry(item) : { board: null, registered: false };
  usePageTitle(`${board?.name ?? "사역"} 전체 대본`);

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
        <Message tone="error">이 사역에는 대본이 없습니다.</Message>
        {back}
      </div>
    );
  }

  return (
    <div>
      {back}
      <h1 className="text-[22px] font-bold leading-snug break-words">{board.name} 전체 대본</h1>
      <div className="mt-4 space-y-4">
        {registered && (
          <Card>
            {item.script ? (
              <p className="whitespace-pre-wrap break-words text-base leading-relaxed">{item.script}</p>
            ) : (
              <p className="text-sm text-taupe">등록된 대본이 없습니다.</p>
            )}
          </Card>
        )}
        {!registered && groupByTitle(board.scenes).map((g) => (
          <Card key={g.title}>
            <h2 className="text-lg font-bold">{g.title}</h2>
            <div className="mt-3 space-y-3">
              {g.scenes.flatMap((s, si) =>
                s.blocks.map((b, bi) => {
                  const key = `${si}-${bi}`;
                  if (b.k === "say")
                    return (
                      <div key={key}>
                        {b.who && <div className="text-[13px] font-bold text-brand">{whoLabel(b.who)}</div>}
                        <p className="whitespace-pre-line break-keep text-base leading-relaxed">{b.t}</p>
                      </div>
                    );
                  if (b.k === "act")
                    return (
                      <p key={key} className="whitespace-pre-line break-keep rounded-lg bg-cream px-3 py-2 text-[15px] leading-relaxed text-taupe">
                        {b.t}
                      </p>
                    );
                  return (
                    <div key={key}>
                      <div className="text-[13px] font-bold text-brand">[팀원 역할]</div>
                      {b.t.map((line, li) => (
                        <p key={li} className="break-keep text-base leading-relaxed">
                          {line}
                        </p>
                      ))}
                    </div>
                  );
                }),
              )}
            </div>
          </Card>
        ))}
      </div>
      <div className="mt-4">{back}</div>
    </div>
  );
}
