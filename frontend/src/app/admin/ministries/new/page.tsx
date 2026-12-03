"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import MinistryForm from "@/components/MinistryForm";
import PhotoPicker from "@/components/PhotoPicker";
import { post, upload } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";
import { CUTS_PER_UPLOAD, MAX_CUTS, type MinistryDetail } from "@/lib/ministries";

export default function NewMinistryPage() {
  usePageTitle("새 사역");
  const router = useRouter();
  const [files, setFiles] = useState<File[]>([]);
  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">새 사역</h1>
      <div className="mt-5">
        <MinistryForm
          submitLabel="등록"
          extra={
            <div>
              <PhotoPicker files={files} onChange={setFiles} max={MAX_CUTS} />
              <p className="mt-2 text-sm text-taupe">
                스토리보드로 보여 줄 컷 이미지를 순서대로 골라 주세요(선택). 올리면 이 사역에 들어갔을 때 스토리보드가 먼저 나옵니다. 순서는
                등록한 뒤 수정 화면에서 바꿀 수 있어요.
              </p>
            </div>
          }
          onSubmit={async (v) => {
            const m = await post<MinistryDetail>("/ministries", v);
            try {
              for (let i = 0; i < files.length; i += CUTS_PER_UPLOAD) {
                const form = new FormData();
                files.slice(i, i + CUTS_PER_UPLOAD).forEach((f) => form.append("files", f));
                await upload<MinistryDetail>(`/ministries/${m.id}/cuts`, form);
              }
            } catch (e) {
              // 사역은 이미 만들어졌으므로 다시 등록하지 않도록 수정 화면으로 보냅니다.
              alert(`사역은 등록했지만 컷 이미지를 올리지 못했습니다. (${e instanceof Error ? e.message : "오류"})\n수정 화면에서 다시 올려 주세요.`);
              router.replace(`/admin/ministries/${m.id}/edit`);
              return;
            }
            router.replace(`/ministries/${m.id}`);
          }}
        />
      </div>
    </div>
  );
}
