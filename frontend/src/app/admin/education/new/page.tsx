"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import PhotoPicker from "@/components/PhotoPicker";
import { Button, Message } from "@/components/ui";
import { api, del, post, upload } from "@/lib/api";
import { MAX_PHOTOS, type EducationDetail, type EducationTag } from "@/lib/education";
import { usePageTitle } from "@/lib/hooks";

export default function NewEducationPage() {
  usePageTitle("오늘의 선교 올리기");
  const router = useRouter();
  const [tags, setTags] = useState<EducationTag[] | null>(null);
  const [tagId, setTagId] = useState<number | null>(null);
  const [newTag, setNewTag] = useState("");
  const [manage, setManage] = useState(false);
  const [files, setFiles] = useState<File[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadTags = () =>
    api<EducationTag[]>("/admin/education/tags")
      .then(setTags)
      .catch((e) => setError(e.message));

  useEffect(() => {
    loadTags();
  }, []);

  const selected = tags?.find((t) => t.id === tagId) ?? null;

  async function addTag(e: React.FormEvent) {
    e.preventDefault();
    const name = newTag.trim();
    if (!name) return;
    setError(null);
    try {
      const t = await post<EducationTag>("/admin/education/tags", { name });
      setNewTag("");
      await loadTags();
      setTagId(t.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "태그를 만들지 못했습니다.");
    }
  }

  async function removeTag(t: EducationTag) {
    if (!confirm(`'${t.name}' 태그를 삭제할까요? 이미 올린 자료의 제목은 그대로 남습니다.`)) return;
    setError(null);
    try {
      await del(`/admin/education/tags/${t.id}`);
      if (tagId === t.id) setTagId(null);
      await loadTags();
    } catch (err) {
      setError(err instanceof Error ? err.message : "태그를 삭제하지 못했습니다.");
    }
  }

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
      if (tagId !== null) form.append("tag_id", String(tagId));
      files.forEach((f) => form.append("files", f));
      const created = await upload<EducationDetail>("/education", form);
      router.replace(`/education/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "올리지 못했습니다. 잠시 후 다시 시도해 주세요.");
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">오늘의 선교 올리기</h1>
      <form onSubmit={submit} className="mt-5 space-y-6">
        <section aria-labelledby="tag-title">
          <div className="flex items-center justify-between">
            <h2 id="tag-title" className="text-base font-bold">
              태그 고르기
            </h2>
            <button
              type="button"
              onClick={() => setManage((m) => !m)}
              aria-pressed={manage}
              className="min-h-11 rounded-full px-3 text-sm font-bold text-brand"
            >
              {manage ? "관리 끝내기" : "태그 관리"}
            </button>
          </div>
          <p className="mt-1 text-sm text-taupe">태그를 누르고 올리면 &lsquo;기후 1&rsquo;, &lsquo;기후 2&rsquo;처럼 번호가 자동으로 붙어요.</p>

          {tags === null && !error && <p className="mt-3 text-sm text-taupe">불러오는 중…</p>}
          {tags && tags.length === 0 && <p className="mt-3 text-sm text-taupe">아직 태그가 없어요. 아래에서 만들어 보세요.</p>}

          <ul className="mt-3 flex flex-wrap gap-2">
            {tags?.map((t) => (
              <li key={t.id} className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => setTagId(tagId === t.id ? null : t.id)}
                  aria-pressed={tagId === t.id}
                  className={`min-h-11 rounded-full px-4 text-base font-bold ${
                    tagId === t.id ? "bg-brand text-white" : "bg-white text-brand-deep shadow-card"
                  }`}
                >
                  {t.name}
                </button>
                {manage && (
                  <button
                    type="button"
                    onClick={() => removeTag(t)}
                    aria-label={`${t.name} 태그 삭제`}
                    className="min-h-11 rounded-full bg-rose/10 px-3 text-sm font-bold text-rose"
                  >
                    삭제
                  </button>
                )}
              </li>
            ))}
          </ul>

          <div className="mt-3 flex gap-2">
            <label htmlFor="new-tag" className="sr-only">
              새 태그 이름
            </label>
            <input
              id="new-tag"
              suppressHydrationWarning
              value={newTag}
              onChange={(e) => setNewTag(e.target.value)}
              maxLength={20}
              placeholder="새 태그 (예: 기후, 음식)"
              autoComplete="off"
              className="min-h-11 flex-1 rounded-full border border-sand bg-white px-4 text-base focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand"
            />
            <button
              type="button"
              onClick={(e) => addTag(e as unknown as React.FormEvent)}
              disabled={!newTag.trim()}
              className="min-h-11 rounded-full bg-cream px-4 text-base font-bold text-brand-deep disabled:opacity-50"
            >
              태그 추가
            </button>
          </div>
        </section>

        <p className="rounded-card bg-cream px-4 py-3 text-base" aria-live="polite">
          {selected ? (
            <>
              올리면 제목이 <b>{selected.next_title}</b> 로 만들어져요.
            </>
          ) : (
            "태그를 고르지 않으면 올린 날짜가 제목이 돼요."
          )}{" "}
          <span className="text-sm text-taupe">제목은 올린 뒤에 바꿀 수 있어요.</span>
        </p>

        <PhotoPicker
          files={files}
          onChange={setFiles}
          max={MAX_PHOTOS}
          action={
            <Button type="submit" busy={busy}>
              {busy ? "올리는 중…" : "등록"}
            </Button>
          }
        />
        {error && <Message tone="error">{error}</Message>}
      </form>
    </div>
  );
}
