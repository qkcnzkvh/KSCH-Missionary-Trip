"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import PhotoPicker from "@/components/PhotoPicker";
import { Button, Message } from "@/components/ui";
import { upload } from "@/lib/api";
import { MAX_PHOTOS, type EducationDetail } from "@/lib/education";
import { usePageTitle } from "@/lib/hooks";

export default function NewEducationPage() {
  usePageTitle("새 교육 자료");
  const router = useRouter();
  const [files, setFiles] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (files.length === 0) {
      setError("사진을 한 장 이상 선택해 주세요.");
      return;
    }
    setBusy(true);
    try {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      const post = await upload<EducationDetail>("/education", form);
      router.replace(`/education/${post.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "올리지 못했습니다. 잠시 후 다시 시도해 주세요.");
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">새 교육 자료</h1>
      <form onSubmit={submit} className="mt-5 space-y-5">
        <p className="text-sm text-taupe">사진만 올리면 됩니다. 제목은 올린 날짜로 자동으로 붙고, 같은 날 또 올리면 (2), (3)으로 구분돼요.</p>
        <PhotoPicker files={files} onChange={setFiles} max={MAX_PHOTOS} />
        {error && <Message tone="error">{error}</Message>}
        <Button type="submit" busy={busy}>
          {busy ? "올리는 중…" : "등록"}
        </Button>
      </form>
    </div>
  );
}
