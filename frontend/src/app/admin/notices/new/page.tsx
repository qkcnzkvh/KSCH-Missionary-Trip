"use client";

import { useRouter } from "next/navigation";
import NoticeForm from "@/components/NoticeForm";
import { post } from "@/lib/api";
import { notifyNoticesChanged, type NoticeDetail } from "@/lib/notices";
import { usePageTitle } from "@/lib/hooks";

export default function NewNoticePage() {
  usePageTitle("새 공지");
  const router = useRouter();
  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">새 공지 작성</h1>
      <div className="mt-5">
        <NoticeForm
          submitLabel="등록"
          onSubmit={async (v) => {
            const n = await post<NoticeDetail>("/notices", v);
            notifyNoticesChanged();
            router.replace(`/notices/${n.id}`);
          }}
        />
      </div>
    </div>
  );
}
