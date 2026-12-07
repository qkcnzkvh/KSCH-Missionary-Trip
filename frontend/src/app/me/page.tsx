"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Badge, Button, Card, Field, ListRow, Message, SectionTitle } from "@/components/ui";
import { api, patch, post } from "@/lib/api";
import { useAuth, type User } from "@/lib/auth";
import { formatPhone } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";
import { ADMIN_NAV_ITEMS } from "@/lib/nav";
import { isMaster, isStaff, ROLE_LABEL } from "@/lib/roles";

export default function MePage() {
  usePageTitle("내 정보");
  const { user, setUser, logout } = useAuth();
  const [pending, setPending] = useState(0); // 관리자: 확인 대기 중인 불참 수
  const [notionNew, setNotionNew] = useState(0); // 관리자: Notion 동기화가 새로 만들거나 고친 사유 수
  const isAdmin = isStaff(user);

  useEffect(() => {
    if (!isAdmin) return;
    api<{ count: number }>("/admin/absences/pending-count")
      .then((r) => setPending(r.count))
      .catch(() => setPending(0));
    api<{ count: number }>("/admin/absences/notion-new-count")
      .then((r) => setNotionNew(r.count))
      .catch(() => setNotionNew(0));
  }, [isAdmin]);

  if (!user) return null;

  return (
    <div>
      <div className="flex items-center gap-3 pt-2">
        <div className="flex h-14 w-14 items-center justify-center rounded-full bg-brand text-xl font-bold text-white">
          {user.name.slice(0, 1)}
        </div>
        <div className="min-w-0">
          <h1 className="truncate text-xl font-bold">{user.name}</h1>
          <div className="truncate text-sm text-taupe">{formatPhone(user.phone)}</div>
        </div>
        <div className="ml-auto">
          <Badge tone={user.role === "member" ? "brand" : "rose"}>{ROLE_LABEL[user.role]}</Badge>
        </div>
      </div>

      <Card className="mt-5 py-1">
        <ListRow href="/attendance" title="출석 현황" sub="팀원별 출석률과 출석부" />
        <ListRow href="/absences" title="불참 사유 제출·내역" sub="참석하지 못하는 날짜를 미리 알려 주세요" />
      </Card>

      {isStaff(user) && (
        <>
          <SectionTitle title="관리자 메뉴" />
          <Card className="py-1">
            {ADMIN_NAV_ITEMS.filter((i) => !i.masterOnly || isMaster(user)).map((i) => (
              <ListRow
                key={i.href}
                title={i.label}
                href={i.href}
                right={
                  i.href === "/admin/absences" && (pending > 0 || notionNew > 0) ? (
                    <span className="flex items-center gap-1.5">
                      {notionNew > 0 && <Badge tone="brand">Notion 새 사유 {notionNew}건</Badge>}
                      {pending > 0 && <Badge tone="rose">대기 {pending}건</Badge>}
                    </span>
                  ) : undefined
                }
              />
            ))}
          </Card>
        </>
      )}

      <SectionTitle title="내 정보 수정" />
      <ProfileForm user={user} onSaved={setUser} />

      <SectionTitle title="비밀번호 변경" />
      <PasswordForm />

      <div className="mt-8">
        <Button variant="ghost" onClick={logout}>
          로그아웃
        </Button>
      </div>
    </div>
  );
}

function ProfileForm({ user, onSaved }: { user: User; onSaved: (u: User) => void }) {
  const [name, setName] = useState(user.name);
  const [msg, setMsg] = useState<{ tone: "error" | "success"; text: string } | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      onSaved(await patch<User>("/users/me", { name }));
      setMsg({ tone: "success", text: "저장되었습니다." });
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof Error ? err.message : "저장 실패" });
    }
  }

  return (
    <Card>
      <form onSubmit={submit} className="space-y-4">
        <Field label="이름" name="name" autoComplete="name" required maxLength={50} value={name} onChange={(e) => setName(e.target.value)} />
        <Field label="전화번호" value={formatPhone(user.phone)} disabled hint="로그인에 사용하는 번호라 변경할 수 없습니다." />
        {msg && <Message tone={msg.tone}>{msg.text}</Message>}
        <Button type="submit">저장</Button>
      </form>
    </Card>
  );
}

function PasswordForm() {
  const [cur, setCur] = useState("");
  const [next, setNext] = useState("");
  const [msg, setMsg] = useState<{ tone: "error" | "success"; text: string } | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      await post("/users/me/password", { current_password: cur, new_password: next });
      setCur("");
      setNext("");
      setMsg({ tone: "success", text: "비밀번호가 변경되었습니다." });
    } catch (err) {
      setMsg({ tone: "error", text: err instanceof Error ? err.message : "변경 실패" });
    }
  }

  return (
    <Card>
      <form onSubmit={submit} className="space-y-4">
        <Field label="현재 비밀번호" name="current-password" type="password" inputMode="numeric" autoComplete="current-password" required value={cur} onChange={(e) => setCur(e.target.value)} />
        <Field label="새 비밀번호" name="new-password" type="password" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} autoComplete="new-password" required value={next} onChange={(e) => setNext(e.target.value.replace(/\D/g, "").slice(0, 4))} hint="숫자 4자리" />
        {msg && <Message tone={msg.tone}>{msg.text}</Message>}
        <Button type="submit">변경</Button>
      </form>
    </Card>
  );
}
