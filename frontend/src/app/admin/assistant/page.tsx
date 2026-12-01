"use client";

import { useEffect, useRef, useState } from "react";
import { ActionButton, Button, Card, Field, LoadingText, Message } from "@/components/ui";
import { api, del, upload } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";

type Doc = { id: number; title: string; size_bytes: number; created_at: string };

const MAX_MB = 15;

function size(bytes: number) {
  return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)}MB` : `${Math.max(1, Math.round(bytes / 1024))}KB`;
}

export default function AdminAssistantPage() {
  usePageTitle("AI 교육자료");
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [title, setTitle] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState<{ tone: "error" | "success"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = () =>
    api<Doc[]>("/admin/assistant/documents")
      .then(setDocs)
      .catch((e) => setMsg({ tone: "error", text: e.message }));

  useEffect(() => {
    load();
  }, []);

  function pick(f: File | null) {
    setMsg(null);
    if (f && f.size > MAX_MB * 1024 * 1024) {
      setMsg({ tone: "error", text: `PDF는 ${MAX_MB}MB 이하만 올릴 수 있습니다.` });
      return;
    }
    setFile(f);
    if (f && !title) setTitle(f.name.replace(/\.pdf$/i, "").slice(0, 100));
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return setMsg({ tone: "error", text: "PDF 파일을 선택해 주세요." });
    setMsg(null);
    setBusy(true);
    try {
      const form = new FormData();
      form.append("title", title);
      form.append("file", file);
      await upload("/admin/assistant/documents", form);
      setTitle("");
      setFile(null);
      if (fileRef.current) fileRef.current.value = "";
      setMsg({ tone: "success", text: "교육자료를 올렸습니다. 이제 AI 도우미가 이 자료로 답합니다." });
      await load();
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof Error ? err.message : "올리지 못했습니다. 잠시 후 다시 시도해 주세요." });
    } finally {
      setBusy(false);
    }
  }

  async function remove(d: Doc) {
    if (!confirm(`"${d.title}" 자료를 삭제할까요? AI 도우미가 더 이상 이 자료로 답하지 않으며 되돌릴 수 없습니다.`)) return;
    setMsg(null);
    try {
      await del(`/admin/assistant/documents/${d.id}`);
      await load();
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof Error ? err.message : "삭제하지 못했습니다." });
    }
  }

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">AI 교육자료</h1>
      <p className="mt-1 text-sm text-taupe">올린 PDF를 AI 도우미가 근거로 삼습니다. 텍스트, 표, 이미지가 있는 PDF 모두 가능합니다.</p>

      {msg && (
        <div className="mt-4">
          <Message tone={msg.tone}>{msg.text}</Message>
        </div>
      )}

      <form onSubmit={submit} className="mt-5 space-y-4">
        <Field label="자료 이름" name="title" required maxLength={100} value={title} onChange={(e) => setTitle(e.target.value)} />
        <div>
          <label htmlFor="pdf" className="mb-1 block text-sm font-bold">
            PDF 파일 (최대 {MAX_MB}MB)
          </label>
          <input
            id="pdf"
            ref={fileRef}
            type="file"
            accept="application/pdf,.pdf"
            onChange={(e) => pick(e.target.files?.[0] ?? null)}
            className="block min-h-11 w-full rounded-2xl border border-sand bg-white p-2 text-base"
          />
        </div>
        <Button type="submit" busy={busy}>
          {busy ? "올리는 중…" : "올리기"}
        </Button>
      </form>

      <h2 className="mb-3 mt-8 text-lg font-bold">올라간 자료{docs ? ` (${docs.length}건)` : ""}</h2>
      {!docs ? (
        <LoadingText />
      ) : docs.length === 0 ? (
        <p className="text-base text-taupe">아직 올린 자료가 없습니다.</p>
      ) : (
        <ul className="space-y-3">
          {docs.map((d) => (
            <li key={d.id}>
              <Card className="flex items-center gap-3 p-4">
                <div className="min-w-0 flex-1">
                  <div className="truncate text-base font-bold">{d.title}</div>
                  <div className="text-sm text-taupe tabular-nums">
                    {size(d.size_bytes)} · {d.created_at.slice(0, 10)}
                  </div>
                </div>
                <ActionButton danger onClick={() => remove(d)}>
                  삭제
                </ActionButton>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
