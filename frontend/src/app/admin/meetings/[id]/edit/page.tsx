"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import MeetingForm from "@/components/MeetingForm";
import { LoadingText, Message } from "@/components/ui";
import { api, patch } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import type { Meeting } from "@/lib/meetings";

export default function EditMeetingPage() {
  usePageTitle("모임 수정");
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Meeting>(`/meetings/${id}`)
      .then(setMeeting)
      .catch((e) => setError(e.message));
  }, [id]);

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">모임 수정</h1>
      <div className="mt-5">
        {error && <Message tone="error">{error}</Message>}
        {!meeting && !error && <LoadingText />}
        {meeting && (
          <MeetingForm
            initial={{
              title: meeting.title,
              date: meeting.date,
              start_time: meeting.start_time.slice(0, 5),
              location: meeting.location ?? "",
              description: meeting.description ?? "",
            }}
            submitLabel="저장"
            onSubmit={async (v) => {
              await patch(`/meetings/${id}`, v);
              router.replace(`/meetings/${id}`);
            }}
          />
        )}
      </div>
    </div>
  );
}
