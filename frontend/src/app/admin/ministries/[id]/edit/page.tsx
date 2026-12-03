"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import CutsEditor from "@/components/CutsEditor";
import MinistryForm from "@/components/MinistryForm";
import { LoadingText, Message } from "@/components/ui";
import { api, patch } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import type { MinistryDetail } from "@/lib/ministries";

export default function EditMinistryPage() {
  usePageTitle("사역 수정");
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [item, setItem] = useState<MinistryDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<MinistryDetail>(`/ministries/${id}`)
      .then(setItem)
      .catch((e) => setError(e.message));
  }, [id]);

  if (!item) return error ? <div className="pt-4"><Message tone="error">{error}</Message></div> : <LoadingText />;

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">사역 수정</h1>
      <div className="mt-5">
        <MinistryForm
          submitLabel="저장"
          initial={{ title: item.title, summary: item.summary, description: item.description ?? "", script: item.script ?? "" }}
          onSubmit={async (v) => {
            await patch<MinistryDetail>(`/ministries/${id}`, v);
            router.replace(`/ministries/${id}`);
          }}
        />
      </div>
      <div className="mt-8 border-t border-sand/60 pt-6">
        <CutsEditor ministryId={id} cuts={item.cuts} onChange={(cuts) => setItem({ ...item, cuts })} />
      </div>
    </div>
  );
}
