"use client";

import { useRouter } from "next/navigation";
import MinistryForm from "@/components/MinistryForm";
import { post } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import type { MinistryDetail } from "@/lib/ministries";

export default function NewMinistryPage() {
  usePageTitle("새 사역");
  const router = useRouter();
  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">새 사역</h1>
      <div className="mt-5">
        <MinistryForm
          submitLabel="등록"
          onSubmit={async (v) => {
            const m = await post<MinistryDetail>("/ministries", v);
            router.replace(`/ministries/${m.id}`);
          }}
        />
      </div>
    </div>
  );
}
