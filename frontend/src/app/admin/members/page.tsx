"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ActionButton, Badge, Card, Chip, Message } from "@/components/ui";
import { api, patch } from "@/lib/api";
import { useAuth, type User as SessionUser } from "@/lib/auth";
import { formatPhone } from "@/lib/format";
import { usePageTitle, useQueryState } from "@/lib/hooks";
import { ROLE_LABEL } from "@/lib/roles";

// 회원 목록의 한 줄. 가입 전 명단(출석 기록만 있는 팀원)은 전화번호가 없습니다.
type User = Omit<SessionUser, "phone"> & { phone: string | null; unclaimed?: boolean; linked_roster?: boolean };

const FILTERS = [
  { key: "", label: "전체" },
  { key: "pending", label: "승인 대기" },
  { key: "active", label: "활성" },
  { key: "disabled", label: "비활성" },
] as const;

const STATUS_LABEL = { pending: "승인 대기", active: "활성", disabled: "비활성" } as const;
const STATUS_TONE = { pending: "rose", active: "brand", disabled: "muted" } as const;

export default function AdminMembersPage() {
  const { user: me } = useAuth();
  usePageTitle("회원 관리");
  const [filterRaw, setFilter] = useQueryState("status", ""); // 주소에 보관: 새로고침·공유해도 유지
  const filter = FILTERS.some((f) => f.key === filterRaw) ? filterRaw : "";
  const [users, setUsers] = useState<User[]>([]);
  const [error, setError] = useState<string | null>(null);

  const latest = useRef(0); // 이전 필터 요청의 늦은 응답이 최신 결과를 덮어쓰지 않도록
  const load = useCallback(async () => {
    const mine = ++latest.current;
    try {
      const data = await api<User[]>(`/admin/users${filter ? `?status_filter=${filter}` : ""}`);
      if (mine !== latest.current) return;
      setUsers(data);
      setError(null);
    } catch (e) {
      if (mine !== latest.current) return;
      setError(e instanceof Error ? e.message : "불러오기 실패");
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  async function update(id: number, body: { role?: string; status?: string }) {
    try {
      await patch(`/admin/users/${id}`, body);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "변경 실패");
    }
  }

  return (
    <div>
      <h1 className="pt-2 text-2xl font-bold">회원 관리</h1>

      <div className="-mx-5 mt-4 flex gap-2 overflow-x-auto px-5 pb-1">
        {FILTERS.map((f) => (
          <Chip key={f.key} active={filter === f.key} onClick={() => setFilter(f.key)}>
            {f.label}
          </Chip>
        ))}
      </div>

      {error && (
        <div className="mt-4">
          <Message tone="error">{error}</Message>
        </div>
      )}

      <div className="mt-4 space-y-3">
        {users.map((u) => {
          const isMe = u.id === me?.id;
          return (
            <Card key={u.id}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate font-bold">
                    {u.name} {isMe && <span className="text-sm font-semibold text-taupe">(나)</span>}
                  </div>
                  <div className="truncate text-sm text-taupe">{u.phone ? formatPhone(u.phone) : "아직 가입 전 (명단만 등록)"}</div>
                  {u.linked_roster && <div className="text-sm font-semibold text-brand">기존 출석 기록과 연결된 가입이에요</div>}
                </div>
                <div className="flex shrink-0 flex-col items-end gap-1">
                  <Badge tone={STATUS_TONE[u.status]}>{STATUS_LABEL[u.status]}</Badge>
                  {u.role !== "member" && <Badge tone="rose">{ROLE_LABEL[u.role]}</Badge>}
                </div>
              </div>

              {!isMe && u.unclaimed && (
                <div className="mt-3 flex flex-wrap gap-2">
                  <ActionButton onClick={() => confirm(`${u.name}님을 명단에서 뺄까요? 출석 기록은 남지만 출석부에는 더 이상 나오지 않습니다.`) && update(u.id, { status: "disabled" })}>
                    명단에서 빼기
                  </ActionButton>
                </div>
              )}

              {!isMe && !u.unclaimed && u.role !== "owner" && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {u.status !== "active" && (
                    <ActionButton primary onClick={() => update(u.id, { status: "active" })}>
                      {u.status === "pending" ? "승인" : "활성화"}
                    </ActionButton>
                  )}
                  {u.status === "active" && (
                    <ActionButton onClick={() => update(u.id, { status: "disabled" })}>비활성화</ActionButton>
                  )}
                  {u.role !== "member" && (
                    <ActionButton onClick={() => update(u.id, { role: "member" })}>일반 팀원으로</ActionButton>
                  )}
                  {u.role !== "manager" && (
                    <ActionButton onClick={() => confirm(`${u.name}님을 중간 관리자로 지정할까요? 회원 개인정보(전화번호)는 볼 수 없습니다.`) && update(u.id, { role: "manager" })}>
                      중간 관리자로
                    </ActionButton>
                  )}
                  {u.role !== "admin" && (
                    <ActionButton onClick={() => confirm(`${u.name}님을 마스터로 지정할까요? 모든 회원 정보를 볼 수 있습니다.`) && update(u.id, { role: "admin" })}>
                      마스터로
                    </ActionButton>
                  )}
                </div>
              )}
            </Card>
          );
        })}
        {users.length === 0 && !error && (
          <p className="py-10 text-center text-sm text-taupe">해당하는 회원이 없습니다.</p>
        )}
      </div>
    </div>
  );
}
