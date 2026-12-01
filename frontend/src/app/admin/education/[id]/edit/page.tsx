"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import PhotoPicker from "@/components/PhotoPicker";
import { ActionButton, Button, Card, Field, LoadingText, Message, TextArea } from "@/components/ui";
import { api, del, patch, upload } from "@/lib/api";
import { MAX_PHOTOS, photoUrl, type EducationDetail } from "@/lib/education";
import { usePageTitle } from "@/lib/hooks";

export default function EditEducationPage() {
  usePageTitle("교육 자료 수정");
  const { id } = useParams<{ id: string }>();
  const [post, setPost] = useState<EducationDetail | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [msg, setMsg] = useState<{ tone: "error" | "success"; text: string } | null>(null);
  const [busy, setBusy] = useState<"info" | "photos" | null>(null);

  const apply = (p: EducationDetail) => {
    setPost(p);
    setTitle(p.title);
    setDescription(p.description ?? "");
  };

  useEffect(() => {
    api<EducationDetail>(`/education/${id}`)
      .then(apply)
      .catch((e) => setMsg({ tone: "error", text: e.message }));
  }, [id]);

  async function saveInfo(e: React.FormEvent) {
    e.preventDefault();
    setMsg(null);
    setBusy("info");
    try {
      apply(await patch<EducationDetail>(`/education/${id}`, { title, description }));
      setMsg({ tone: "success", text: "저장되었습니다." });
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof Error ? err.message : "저장하지 못했습니다." });
    } finally {
      setBusy(null);
    }
  }

  async function addPhotos() {
    setMsg(null);
    setBusy("photos");
    try {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      apply(await upload<EducationDetail>(`/education/${id}/photos`, form));
      setFiles([]);
      setMsg({ tone: "success", text: "사진을 추가했습니다." });
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof Error ? err.message : "올리지 못했습니다. 잠시 후 다시 시도해 주세요." });
    } finally {
      setBusy(null);
    }
  }

  async function removePhoto(photoId: number, n: number) {
    if (!confirm(`사진 ${n}번을 삭제할까요? 되돌릴 수 없습니다.`)) return;
    setMsg(null);
    try {
      apply(await del(`/education/${id}/photos/${photoId}`).then(() => api<EducationDetail>(`/education/${id}`)));
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof Error ? err.message : "삭제하지 못했습니다." });
    }
  }

  if (!post) return msg ? <div className="pt-4"><Message tone={msg.tone}>{msg.text}</Message></div> : <LoadingText />;

  const room = MAX_PHOTOS - post.photos.length;

  return (
    <div>
      <Link href={`/education/${id}`} className="-ml-1 inline-flex min-h-11 items-center text-sm font-bold text-taupe">
        ← 교육 자료로 돌아가기
      </Link>
      <h1 className="mt-1 text-2xl font-bold">수정·사진 관리</h1>

      {msg && (
        <div className="mt-4">
          <Message tone={msg.tone}>{msg.text}</Message>
        </div>
      )}

      <form onSubmit={saveInfo} className="mt-5 space-y-4">
        <Field label="제목" name="title" required maxLength={100} value={title} onChange={(e) => setTitle(e.target.value)} />
        <TextArea label="설명 (선택)" name="description" rows={4} maxLength={2000} value={description} onChange={(e) => setDescription(e.target.value)} />
        <Button type="submit" busy={busy === "info"}>
          제목·설명 저장
        </Button>
      </form>

      <h2 className="mb-3 mt-8 text-lg font-bold">올라간 사진 ({post.photos.length}장)</h2>
      <ul className="space-y-3">
        {post.photos.map((ph, i) => (
          <li key={ph.id}>
            <Card className="flex items-center gap-3 p-3">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={photoUrl(ph.id)}
                alt={`사진 ${i + 1}`}
                width={96}
                height={96}
                className="h-24 w-24 shrink-0 rounded-2xl bg-cream object-cover"
              />
              <div className="min-w-0 flex-1">
                <div className="text-base font-bold">사진 {i + 1}</div>
                <div className="text-sm text-taupe tabular-nums">
                  {ph.width}×{ph.height}
                </div>
              </div>
              {post.photos.length > 1 && (
                <ActionButton danger onClick={() => removePhoto(ph.id, i + 1)}>
                  삭제
                </ActionButton>
              )}
            </Card>
          </li>
        ))}
      </ul>
      {post.photos.length === 1 && (
        <p className="mt-2 text-sm text-taupe">마지막 한 장은 삭제할 수 없습니다. 자료 전체를 지우려면 상세 화면에서 삭제해 주세요.</p>
      )}

      <h2 className="mb-3 mt-8 text-lg font-bold">사진 추가</h2>
      {room > 0 ? (
        <div className="space-y-4">
          <PhotoPicker files={files} onChange={setFiles} max={room} />
          {files.length > 0 && (
            <Button type="button" onClick={addPhotos} busy={busy === "photos"}>
              {busy === "photos" ? "올리는 중…" : `${files.length}장 추가`}
            </Button>
          )}
        </div>
      ) : (
        <p className="text-sm text-taupe">한 자료에는 사진을 {MAX_PHOTOS}장까지 올릴 수 있습니다.</p>
      )}
    </div>
  );
}
