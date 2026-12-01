// 권한 3단계: 일반(member) < 중간 관리자(manager) < 마스터(admin, 서버 값은 'admin')
export type Role = "member" | "manager" | "admin";

export const ROLE_LABEL: Record<Role, string> = { member: "팀원", manager: "중간 관리자", admin: "마스터" };

// 화면 표시·이동 편의용입니다. 실제 권한 검증은 백엔드 API 가 수행합니다.
export const isStaff = (u: { role: Role } | null | undefined) => u?.role === "manager" || u?.role === "admin";
export const isMaster = (u: { role: Role } | null | undefined) => u?.role === "admin";
