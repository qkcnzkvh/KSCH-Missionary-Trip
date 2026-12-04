"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, post } from "@/lib/api";
import { activateCache, clearCache } from "@/lib/cache";
import type { Role } from "@/lib/roles";

export type User = {
  id: number;
  phone: string;
  name: string;
  role: Role;
  status: "pending" | "active" | "disabled";
  created_at: string;
};

type AuthState = {
  user: User | null;
  loading: boolean;
  login: (phone: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  setUser: (u: User | null) => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  // 자식 화면이 첫 그림을 그리기 전에 이 회원의 저장본(오프라인 캐시)을 불러옵니다. (같은 회원이면 아무 일도 안 함)
  activateCache(user?.id ?? null);

  useEffect(() => {
    api<User | null>("/auth/session") // 로그아웃 상태여도 200(null) 이라 콘솔에 오류가 남지 않음
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (phone: string, password: string) => {
    setUser(await post<User>("/auth/login", { phone, password }));
  }, []);

  const logout = useCallback(async () => {
    await post("/auth/logout").catch(() => {});
    clearCache(); // 공용 기기에 이전 회원의 데이터가 남지 않도록
    activateCache(null);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, setUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
