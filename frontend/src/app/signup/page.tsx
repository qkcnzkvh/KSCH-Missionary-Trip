"use client";

import Link from "next/link";
import { useState } from "react";
import { CheckIcon } from "@/components/Icons";
import { Button, Card, Field, Message } from "@/components/ui";
import { post } from "@/lib/api";
import { formatPhone } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";

export default function SignupPage() {
  usePageTitle("가입");
  const [form, setForm] = useState({ name: "", phone: "", password: "", confirm: "" });
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (form.password !== form.confirm) {
      setError("비밀번호가 서로 일치하지 않습니다.");
      return;
    }
    setBusy(true);
    try {
      await post("/auth/signup", { name: form.name, phone: form.phone, password: form.password });
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "가입 신청에 실패했습니다.");
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="mt-16">
        <Card className="py-10 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-brand/10 text-brand">
            <CheckIcon className="h-7 w-7" />
          </div>
          <h1 className="mt-3 text-xl font-bold">가입 신청이 완료되었습니다</h1>
          <p className="mt-2 text-sm text-taupe">관리자가 승인하면 로그인할 수 있어요.</p>
        </Card>
        <div className="mt-5">
          <Link href="/login">
            <Button type="button">로그인 화면으로</Button>
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div>
      <h1 className="mt-6 text-display font-bold leading-tight">
        선교팀에
        <br />
        함께해요
      </h1>
      <p className="mt-2 text-sm text-taupe">가입 후 관리자 승인이 완료되면 이용할 수 있습니다.</p>

      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <Field label="이름" name="name" autoComplete="name" required maxLength={50} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <Field
          label="전화번호"
          name="phone"
          spellCheck={false}
          type="tel"
          inputMode="numeric"
          autoComplete="tel"
          required
          value={form.phone}
          onChange={(e) => setForm({ ...form, phone: formatPhone(e.target.value) })}
          placeholder="010-1234-5678"
          hint="로그인할 때 사용하는 번호입니다."
        />
        <Field label="비밀번호" name="password" type="password" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} autoComplete="new-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value.replace(/\D/g, "").slice(0, 4) })} hint="숫자 4자리" />
        <Field label="비밀번호 확인" type="password" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} autoComplete="new-password" required value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value.replace(/\D/g, "").slice(0, 4) })} />
        {error && <Message tone="error">{error}</Message>}
        <Button type="submit" busy={busy}>
          가입 신청
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-taupe">
        이미 계정이 있나요?{" "}
        <Link href="/login" className="inline-flex min-h-11 items-center font-bold text-brand">
          로그인
        </Link>
      </p>
    </div>
  );
}
