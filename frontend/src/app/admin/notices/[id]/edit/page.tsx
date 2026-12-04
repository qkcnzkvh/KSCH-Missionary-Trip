"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import NoticeForm from "@/components/NoticeForm";
import { Message } from "@/components/ui";
import { api, patch } from "@/lib/api";
import type { NoticeDetail } from "@/lib/notices";
import { usePageTitle } from "@/lib/hooks";

export default function EditNoticePage() {
  usePageTitle("공지 수정");
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [notice, setNotice] = useState<NoticeDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<NoticeDetail>(`/notices/${id}`)
      .then(setNotice)
      .catch((e) => setError(e.message));
  }, [id]);

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">공지 수정</h1>
      <div className="mt-5">
        {error && <Message tone="error">{error}</Message>}
        {notice && (
          <NoticeForm
            initial={{ title: notice.title, content: notice.content, is_pinned: notice.is_pinned }}
            submitLabel="저장"
            onSubmit={async (v) => {
              await patch(`/notices/${id}`, v);
              router.replace(`/notices/${id}`);
            }}
          />
        )}
      </div>
    </div>
  );
}
