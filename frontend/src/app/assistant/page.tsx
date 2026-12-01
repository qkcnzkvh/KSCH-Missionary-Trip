"use client";

import { useEffect, useRef, useState } from "react";
import { Card, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { usePageTitle } from "@/lib/hooks";

type Suggestions = { fixed: string[]; popular: string[] };
type Turn = { role: "user" | "assistant"; text: string; sources?: string[] };

export default function AssistantPage() {
  usePageTitle("AI 도우미");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [suggest, setSuggest] = useState<Suggestions | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [turns, busy]);

  useEffect(() => {
    api<Suggestions>("/assistant/suggestions")
      .then(setSuggest)
      .catch(() => setSuggest(null)); // 추천을 못 불러와도 채팅은 가능
  }, []);

  async function send(e?: React.FormEvent, preset?: string) {
    e?.preventDefault();
    const text = (preset ?? input).trim();
    if (!text || busy) return;
    setError(null);
    setInput("");
    setTurns((t) => [...t, { role: "user", text }]);
    setBusy(true);
    try {
      const res = await fetch("/api/v1/assistant/chat/stream", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text }),
      });
      if (!res.ok || !res.body) {
        const body = await res.json().catch(() => ({}));
        throw new Error(typeof body?.detail === "string" ? body.detail : "답변을 받지 못했습니다. 잠시 후 다시 시도해 주세요.");
      }
      // 서버가 보내는 조각(SSE)을 받는 대로 마지막 답변 말풍선에 이어 붙입니다.
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let started = false;
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split("\n\n");
        buffer = events.pop() ?? "";
        for (const ev of events) {
          const line = ev.split("\n").find((l) => l.startsWith("data:"));
          if (!line) continue;
          const msg = JSON.parse(line.slice(5).trim()) as { delta?: string; done?: boolean; sources?: string[]; error?: string };
          if (msg.error) throw new Error(msg.error);
          if (msg.delta) {
            const piece = msg.delta;
            if (!started) {
              started = true;
              setTurns((t) => [...t, { role: "assistant", text: piece }]);
            } else {
              setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, text: x.text + piece } : x)));
            }
          }
          if (msg.done) {
            const sources = msg.sources ?? [];
            setTurns((t) => t.map((x, i) => (i === t.length - 1 && x.role === "assistant" ? { ...x, sources } : x)));
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "답변을 받지 못했습니다. 잠시 후 다시 시도해 주세요.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-[calc(100dvh-14rem)] flex-col">
      <h1 className="pt-2 text-2xl font-bold">AI 도우미</h1>
      <p className="mt-1 text-sm text-taupe">선교팀 자료를 바탕으로 답합니다. 자료에 없는 내용은 확인할 수 없다고 안내합니다.</p>

      <div className="mt-4 flex-1 space-y-3" aria-live="polite">
        {turns.length === 0 && (
          <>
            <Card className="text-base text-taupe">궁금한 것을 물어보세요. 아래 질문을 눌러 바로 물어볼 수도 있어요.</Card>
            {suggest && (
              <>
                <QuestionList title="이런 걸 물어볼 수 있어요" items={suggest.fixed} onPick={(q) => send(undefined, q)} disabled={busy} />
                {suggest.popular.length > 0 && (
                  <QuestionList title="팀원들이 자주 물어본 질문" items={suggest.popular} onPick={(q) => send(undefined, q)} disabled={busy} />
                )}
              </>
            )}
          </>
        )}
        {turns.map((t, i) => (
          <div key={i} className={t.role === "user" ? "flex justify-end" : "flex justify-start"}>
            <div
              className={`max-w-[85%] whitespace-pre-wrap rounded-card px-4 py-3 text-base ${
                t.role === "user" ? "bg-brand text-white" : "bg-white text-brand-deep shadow-card"
              }`}
            >
              {t.text}
              {t.sources && t.sources.length > 0 && (
                <div className="mt-2 text-sm text-taupe">참고: {t.sources.join(", ")}</div>
              )}
            </div>
          </div>
        ))}
        {busy && <div className="text-sm text-taupe">답변을 만드는 중…</div>}
        {error && <Message tone="error">{error}</Message>}
        <div ref={endRef} />
      </div>

      <form onSubmit={(e) => send(e)} className="sticky bottom-20 mt-4 flex gap-2 bg-cream pb-2 pt-2 lg:bottom-0">
        <label htmlFor="chat-input" className="sr-only">
          질문
        </label>
        <input
          id="chat-input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={1000}
          placeholder="질문을 입력하세요"
          autoComplete="off"
          className="min-h-11 flex-1 rounded-full border border-sand bg-white px-4 text-base focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          className="min-h-11 rounded-full bg-brand px-5 text-base font-bold text-white disabled:opacity-50"
        >
          보내기
        </button>
      </form>
    </div>
  );
}

function QuestionList({
  title,
  items,
  onPick,
  disabled,
}: {
  title: string;
  items: string[];
  onPick: (q: string) => void;
  disabled: boolean;
}) {
  return (
    <section aria-label={title} className="pt-2">
      <h2 className="mb-2 text-sm font-bold text-taupe">{title}</h2>
      <ul className="flex flex-col gap-2">
        {items.map((q) => (
          <li key={q}>
            <button
              type="button"
              onClick={() => onPick(q)}
              disabled={disabled}
              className="min-h-11 w-full rounded-full border border-sand bg-white px-4 py-2 text-left text-base text-brand-deep disabled:opacity-50"
            >
              {q}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
