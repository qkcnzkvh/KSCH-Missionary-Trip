"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, Card, Field, Message } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatPhone } from "@/lib/format";
import { usePageTitle } from "@/lib/hooks";

type Cred = { phone: string; password: string };
type Demo = { member: Cred | null; admin: Cred | null };

export default function LoginPage() {
  usePageTitle("로그인");
  const { login } = useAuth();
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState<Demo | null>(null);

  // 서버에 데모 계정이 설정되어 있을 때만 '데모 체험' 카드를 보여줍니다.
  useEffect(() => {
    api<Demo>("/auth/demo").then(setDemo).catch(() => setDemo(null));
  }, []);

  async function doLogin(p: string, pw: string) {
    setError(null);
    setBusy(true);
    try {
      await login(p, pw); // 성공하면 AppShell 이 홈으로 이동
    } catch (err) {
      setError(err instanceof Error ? err.message : "로그인에 실패했습니다.");
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="mt-10 text-sm font-semibold text-taupe">선교팀 통합 관리</div>
      <h1 className="mt-1 text-display font-bold leading-tight">
        다시 만나서
        <br />
        반가워요
      </h1>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          doLogin(phone, password);
        }}
        className="mt-8 space-y-4"
      >
        <Field
          label="전화번호"
          name="phone"
          type="tel"
          inputMode="numeric"
          autoComplete="username"
          spellCheck={false}
          required
          value={phone}
          onChange={(e) => setPhone(formatPhone(e.target.value))}
          placeholder="010-1234-5678"
        />
        <Field
          label="비밀번호"
          name="password"
          type="password"
          inputMode="numeric"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {error && <Message tone="error">{error}</Message>}
        <Button type="submit" busy={busy}>
          로그인
        </Button>
      </form>

      {demo && (demo.member || demo.admin) && (
        <Card className="mt-6">
          <div className="text-sm font-bold">둘러보기</div>
          <p className="mt-1 text-sm text-taupe">데모 계정으로 로그인해 화면을 미리 확인해 보세요.</p>
          <div className="mt-3 space-y-2">
            {demo.member && (
              <Button type="button" variant="soft" busy={busy} onClick={() => doLogin(demo.member!.phone, demo.member!.password)}>
                팀원 데모로 체험하기
              </Button>
            )}
            {demo.admin && (
              <Button type="button" variant="soft" busy={busy} onClick={() => doLogin(demo.admin!.phone, demo.admin!.password)}>
                관리자 데모로 체험하기
              </Button>
            )}
          </div>
          <p className="mt-3 text-sm text-taupe">
            {demo.member && <>팀원 {formatPhone(demo.member.phone)}</>}
            {demo.member && demo.admin && " · "}
            {demo.admin && <>관리자 {formatPhone(demo.admin.phone)}</>}
          </p>
        </Card>
      )}

      <p className="mt-6 text-center text-sm text-taupe">
        아직 계정이 없나요?{" "}
        <Link href="/signup" className="inline-flex min-h-11 items-center font-bold text-brand">
          가입 신청
        </Link>
      </p>
    </div>
  );
}
