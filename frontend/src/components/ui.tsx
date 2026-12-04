// 공통 UI 조각: 모든 화면이 같은 모양·같은 접근성 기준을 쓰도록 한 곳에서 관리합니다.
// 기준: 터치 영역 44px 이상, 글자 14px 이상, 본문 대비 4.5:1 이상, 모든 입력은 16px 이상.
import Link from "next/link";
import { ChevronRightIcon } from "@/components/Icons";

export function Card({
  children,
  className = "",
  tone = "white",
}: {
  children: React.ReactNode;
  className?: string;
  tone?: "white" | "brand";
}) {
  const bg = tone === "brand" ? "bg-brand text-white" : "bg-white";
  return (
    <div className={`rounded-card p-4 shadow-card ${bg} ${className}`}>{children}</div>
  );
}

export function SectionTitle({
  title,
  href,
  linkLabel = "전체보기",
}: {
  title: string;
  href?: string;
  linkLabel?: string;
}) {
  return (
    <div className="mb-3 mt-7 flex items-center justify-between">
      <h2 className="text-lg font-bold">{title}</h2>
      {href && (
        <Link href={href} className="-my-3 flex min-h-11 items-center text-sm font-semibold text-taupe">
          {linkLabel}
        </Link>
      )}
    </div>
  );
}

export type Tone = "brand" | "rose" | "muted";

// 의미(상태)는 색만이 아니라 항상 글자로도 전달합니다.
export function Badge({ children, tone = "brand" }: { children: React.ReactNode; tone?: Tone }) {
  const tones = {
    brand: "bg-brand/10 text-brand",
    rose: "bg-rose/10 text-rose",
    muted: "bg-sand/30 text-taupe",
  };
  return (
    <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-1 text-sm font-bold ${tones[tone]}`}>
      {children}
    </span>
  );
}

export function PrimaryButton({ children, href }: { children: React.ReactNode; href: string }) {
  return (
    <Link
      href={href}
      className="flex min-h-[52px] w-full items-center justify-center rounded-full bg-brand text-base font-bold text-white active:bg-brand-dark"
    >
      {children}
    </Link>
  );
}

export function ListRow({
  title,
  sub,
  right,
  href,
  leading,
}: {
  title: string;
  sub?: string;
  right?: React.ReactNode;
  href: string;
  leading?: React.ReactNode;
}) {
  return (
    <Link href={href} className="flex min-h-14 items-center gap-3 py-3">
      {leading}
      <div className="min-w-0 flex-1">
        <div className="truncate text-base font-bold">{title}</div>
        {sub && <div className="mt-0.5 truncate text-sm text-taupe">{sub}</div>}
      </div>
      {right}
      <ChevronRightIcon className="h-5 w-5 shrink-0 text-taupe" />
    </Link>
  );
}

// 폼 입력칸: 항상 보이는 라벨 + 입력 + (선택) 안내문. 입력 글자는 16px (iOS 확대 방지).
const inputClass =
  "w-full rounded-2xl border border-taupe/50 bg-white px-4 py-3.5 text-base placeholder:text-hint disabled:bg-cream disabled:text-taupe";

// 날짜·시간 칸은 아이콘만이 아니라 칸 어디를 눌러도 달력/시간 선택이 열리게 합니다.
// (showPicker 를 지원하지 않거나 막히면 브라우저 기본 동작을 그대로 씁니다)
export function openPicker(e: React.SyntheticEvent<HTMLInputElement>) {
  try {
    e.currentTarget.showPicker?.();
  } catch {
    /* 기본 동작 사용 */
  }
}

const PICKER_TYPES = ["date", "time", "datetime-local", "month", "week"];

export function Field({
  label,
  hint,
  ...props
}: { label: string; hint?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-bold">{label}</span>
      {/* 비밀번호 관리자·자동완성 확장이 입력칸에 속성을 덧붙여도 하이드레이션 경고가 뜨지 않게 함 */}
      <input
        suppressHydrationWarning
        {...props}
        onClick={(e) => {
          if (props.type && PICKER_TYPES.includes(props.type)) openPicker(e);
          props.onClick?.(e);
        }}
        className={`${inputClass} ${props.type && PICKER_TYPES.includes(props.type) ? "cursor-pointer" : ""}`}
      />
      {hint && <span className="mt-1.5 block text-sm text-taupe">{hint}</span>}
    </label>
  );
}

export function TextArea({
  label,
  ...props
}: { label: string } & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-bold">{label}</span>
      <textarea {...props} className={`${inputClass} leading-relaxed`} />
    </label>
  );
}

function Spinner() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="mr-2 h-5 w-5 animate-spin motion-reduce:animate-none"
      fill="none"
      stroke="currentColor"
      strokeWidth="3"
      strokeLinecap="round"
    >
      <path d="M12 3a9 9 0 1 0 9 9" />
    </svg>
  );
}

// busy 일 때는 라벨을 유지한 채 스피너를 붙이고 클릭을 막습니다.
export function Button({
  children,
  variant = "primary",
  busy = false,
  compact = false,
  ...props
}: {
  variant?: "primary" | "ghost" | "soft" | "danger";
  busy?: boolean;
  compact?: boolean; // 목록 줄 안에 넣는 작은 버튼 (터치 영역 44px 유지)
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const styles = {
    primary: "bg-brand text-white active:bg-brand-dark",
    ghost: "bg-white text-brand shadow-card",
    soft: "bg-cream text-brand-deep",
    danger: "bg-rose/10 text-rose",
  };
  return (
    <button
      suppressHydrationWarning
      {...props}
      disabled={props.disabled || busy}
      aria-busy={busy || undefined}
      className={`flex items-center justify-center rounded-full font-bold disabled:opacity-60 ${
        compact ? "min-h-11 min-w-11 shrink-0 px-3 text-sm" : "min-h-[52px] w-full text-base"
      } ${styles[variant]}`}
    >
      {busy && <Spinner />}
      {children}
    </button>
  );
}

// 필터·탭용 알약 버튼 (터치 영역 44px)
export function Chip({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`min-h-11 shrink-0 rounded-full px-4 text-sm font-bold ${
        active ? "bg-brand text-white" : "bg-white text-taupe shadow-card"
      }`}
    >
      {children}
    </button>
  );
}

// 카드 안의 작은 동작 버튼 (터치 영역 44px)
export function ActionButton({
  children,
  onClick,
  primary,
  danger,
}: {
  children: React.ReactNode;
  onClick: () => void;
  primary?: boolean;
  danger?: boolean;
}) {
  const style = primary
    ? "bg-brand text-white"
    : danger
      ? "bg-rose/10 text-rose"
      : "bg-cream text-brand-deep";
  return (
    <button type="button" onClick={onClick} className={`min-h-11 rounded-full px-4 text-sm font-bold ${style}`}>
      {children}
    </button>
  );
}

// 오류·성공 안내: 스크린리더에도 읽히도록 live region 으로 알립니다.
export function Message({ tone, children }: { tone: "error" | "success"; children: React.ReactNode }) {
  const c = tone === "error" ? "bg-rose/10 text-rose" : "bg-brand/10 text-brand";
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={`rounded-2xl px-4 py-3 text-sm font-semibold ${c}`}
    >
      {children}
    </div>
  );
}

export function LoadingText() {
  return <p className="py-10 text-center text-sm text-taupe">불러오는 중…</p>;
}

// 불러오는 동안 실제 화면과 같은 모양의 뼈대를 보여 줘서, 데이터가 도착해도 화면이 덜컥 움직이지 않게 합니다.
// '동작 줄이기'를 켠 기기에서는 깜빡임 없이 정지된 회색 막대로 보입니다. (globals.css 의 .skeleton)
export function Skeleton({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`skeleton rounded-lg bg-sand/40 ${className}`} />;
}

export function SkeletonList({ rows = 3, label = "불러오는 중" }: { rows?: number; label?: string }) {
  return (
    <Card className="divide-y divide-sand/30 py-1" >
      <span role="status" className="sr-only">
        {label}
      </span>
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex min-h-[68px] items-center gap-3 px-1 py-3">
          <div className="flex-1 space-y-2">
            <Skeleton className="h-4 w-3/4" />
            <Skeleton className="h-3.5 w-1/2" />
          </div>
          <Skeleton className="h-6 w-14 rounded-full" />
        </div>
      ))}
    </Card>
  );
}

export function SkeletonDetail({ label = "불러오는 중" }: { label?: string }) {
  return (
    <div className="pt-4">
      <span role="status" className="sr-only">
        {label}
      </span>
      <Skeleton className="h-7 w-2/3" />
      <Skeleton className="mt-3 h-4 w-1/3" />
      <Card className="mt-5 space-y-3">
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-5/6" />
        <Skeleton className="h-4 w-2/3" />
      </Card>
    </div>
  );
}

export function ComingSoon({ title }: { title: string }) {
  return (
    <div className="pt-4">
      <h1 className="text-2xl font-bold">{title}</h1>
      <Card className="mt-6 py-10 text-center">
        <div className="text-base font-bold">준비 중입니다</div>
        <p className="mt-1 text-sm text-taupe">다음 개발 단계에서 구현됩니다.</p>
      </Card>
    </div>
  );
}
