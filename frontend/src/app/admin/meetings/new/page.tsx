"use client";

import { useRouter } from "next/navigation";
import MeetingForm from "@/components/MeetingForm";
import { post } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import type { Meeting } from "@/lib/meetings";

export default function NewMeetingPage() {
  usePageTitle("새 모임");
  const router = useRouter();
  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">새 모임 등록</h1>
      <div className="mt-5">
        <MeetingForm
          submitLabel="등록"
          onSubmit={async (v) => {
            const m = await post<Meeting>("/meetings", v);
            router.replace(`/meetings/${m.id}`);
          }}
        />
      </div>
    </div>
  );
}
