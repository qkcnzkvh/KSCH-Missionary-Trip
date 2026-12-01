"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import PhotoPicker from "@/components/PhotoPicker";
import { Button, Field, Message, TextArea } from "@/components/ui";
import { upload } from "@/lib/api";
import { MAX_PHOTOS, type EducationDetail } from "@/lib/education";
import { usePageTitle } from "@/lib/hooks";

export default function NewEducationPage() {
  usePageTitle("새 교육 자료");
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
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
      form.append("title", title);
      form.append("description", description);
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
        <Field label="제목" name="title" required maxLength={100} value={title} onChange={(e) => setTitle(e.target.value)} />
        <TextArea label="설명 (선택)" name="description" rows={4} maxLength={2000} value={description} onChange={(e) => setDescription(e.target.value)} />
        <PhotoPicker files={files} onChange={setFiles} max={MAX_PHOTOS} />
        {error && <Message tone="error">{error}</Message>}
        <Button type="submit" busy={busy}>
          {busy ? "올리는 중…" : "등록"}
        </Button>
      </form>
    </div>
  );
}
