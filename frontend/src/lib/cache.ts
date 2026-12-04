"use client";

// 화면 이동 때마다 같은 데이터를 다시 받지 않도록 하는 조회 캐시 (stale-while-revalidate).
//  - 이미 받은 데이터는 즉시 보여 주고, 오래됐으면(TTL) 뒤에서 조용히 새로 받아 바꿉니다.
//  - 같은 주소를 동시에 요청하면 한 번만 보냅니다.
//  - localStorage 에 회원별로 저장해, 새로고침·재접속·오프라인에서도 마지막 화면을 먼저 보여 줍니다.
//  - 저장·수정·삭제(POST/PUT/PATCH/DELETE)가 성공하면 모든 항목을 '오래됨'으로 바꾸고 열려 있는 화면은 새로 받습니다.
//  - 로그아웃하거나 다른 회원으로 바뀌면 전부 지웁니다.
import { useCallback, useEffect, useRef, useState } from "react";

type Entry = { data: unknown; at: number };

const STORAGE_PREFIX = "kc:cache:v1:";
const MAX_STORED_BYTES = 1_500_000; // localStorage 한도(보통 5MB) 안에서 넉넉히 작게
const DEFAULT_TTL = 30_000;

const mem = new Map<string, Entry>();
const inflight = new Map<string, Promise<unknown>>();
const listeners = new Map<string, Set<() => void>>(); // key → 열려 있는 화면의 '다시 받기'
let scope: string | null = null;
let saveTimer: ReturnType<typeof setTimeout> | null = null;

const storageKey = () => (scope ? STORAGE_PREFIX + scope : null);

function persist() {
  const sk = storageKey();
  if (!sk || typeof window === "undefined") return;
  if (saveTimer) clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    try {
      // 오래 쓰지 않은(오래된) 항목부터 버리며 한도 안에 맞춥니다.
      const rows = [...mem.entries()].sort((a, b) => b[1].at - a[1].at);
      let json = JSON.stringify(Object.fromEntries(rows));
      while (json.length > MAX_STORED_BYTES && rows.length > 0) {
        rows.pop();
        json = JSON.stringify(Object.fromEntries(rows));
      }
      localStorage.setItem(sk, json);
    } catch {
      /* 저장 공간 부족·사생활 보호 모드: 메모리 캐시만 씁니다 */
    }
  }, 300);
}

/** 로그인한 회원이 정해지면 그 회원의 저장본을 불러옵니다. 같은 회원으로 여러 번 불러도 안전합니다. */
export function activateCache(userId: number | null) {
  const next = userId === null ? null : String(userId);
  if (next === scope) return;
  clearCache();
  scope = next;
  if (!next || typeof window === "undefined") return;
  try {
    const raw = localStorage.getItem(STORAGE_PREFIX + next);
    if (raw) for (const [k, v] of Object.entries(JSON.parse(raw) as Record<string, Entry>)) mem.set(k, v);
  } catch {
    /* 깨진 저장본은 무시 */
  }
}

/** 메모리와 저장본을 모두 지웁니다 (로그아웃·회원 전환). */
export function clearCache() {
  mem.clear();
  inflight.clear();
  if (saveTimer) clearTimeout(saveTimer);
  if (typeof window === "undefined") return;
  try {
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const k = localStorage.key(i);
      if (k?.startsWith(STORAGE_PREFIX)) localStorage.removeItem(k);
    }
  } catch {
    /* ignore */
  }
}

/** 저장·수정·삭제 뒤에 부릅니다: 모든 항목을 오래됨으로 바꾸고 열려 있는 화면은 새로 받게 합니다. */
export function invalidateAll() {
  for (const e of mem.values()) e.at = 0;
  inflight.clear();
  persist();
  for (const set of listeners.values()) for (const fn of [...set]) fn();
}

const isFresh = (e: Entry | undefined, ttl: number) => !!e && Date.now() - e.at < ttl;

/** 같은 key 의 진행 중인 요청이 있으면 합치고, 없으면 새로 받아 캐시에 넣습니다. */
export function fetchCached<T>(key: string, fetcher: () => Promise<T>): Promise<T> {
  const running = inflight.get(key) as Promise<T> | undefined;
  if (running) return running;
  const p = fetcher()
    .then((data) => {
      if (inflight.get(key) === p) {
        mem.set(key, { data, at: Date.now() });
        persist();
      }
      return data;
    })
    .finally(() => {
      if (inflight.get(key) === p) inflight.delete(key);
    });
  inflight.set(key, p);
  return p;
}

/** 화면에 들어가기 전에 미리 받아 둡니다 (이미 신선하면 건너뜀). 실패해도 조용히 넘어갑니다. */
export function prefetch<T>(key: string, fetcher: () => Promise<T>, ttl = DEFAULT_TTL) {
  if (isFresh(mem.get(key), ttl)) return;
  fetchCached(key, fetcher).catch(() => {});
}

/** 캐시에 있는 값을 직접 바꿉니다 (예: 화면에서 이미 알고 있는 결과를 반영). */
export function setCached<T>(key: string, data: T) {
  mem.set(key, { data, at: Date.now() });
  persist();
}

export function peekCached<T>(key: string): T | undefined {
  return mem.get(key)?.data as T | undefined;
}

type Options = { ttl?: number; enabled?: boolean };

/**
 * 조회 훅. key 가 null 이거나 enabled=false 면 아무것도 받지 않습니다.
 *  - data: 캐시에 있으면 첫 그림부터 바로 채워집니다 (스켈레톤은 data===undefined 일 때만)
 *  - refreshing: 화면에 값이 있는 채로 뒤에서 새로 받는 중
 *  - error: 값이 없고 받기도 실패했을 때만 설정 (값이 있으면 그대로 보여 줌, 오프라인 대비)
 */
export function useCached<T>(key: string | null, fetcher: () => Promise<T>, { ttl = DEFAULT_TTL, enabled = true }: Options = {}) {
  const active = enabled && key !== null;
  const [, rerender] = useState(0);
  const [error, setError] = useState<Error | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const run = useCallback(
    (force: boolean) => {
      if (!active || key === null) return;
      if (!force && isFresh(mem.get(key), ttl)) return;
      setRefreshing(true);
      setError(null);
      fetchCached(key, () => fetcherRef.current())
        .then(() => setError(null))
        .catch((e: Error) => setError(e))
        .finally(() => {
          setRefreshing(false);
          rerender((n) => n + 1);
        });
    },
    [active, key, ttl],
  );

  useEffect(() => {
    if (!active || key === null) return;
    run(false);
    const fn = () => run(true);
    let set = listeners.get(key);
    if (!set) listeners.set(key, (set = new Set()));
    set.add(fn);
    // 탭으로 돌아오거나 인터넷이 다시 연결되면 오래된 데이터를 새로 받습니다.
    const onVisible = () => document.visibilityState === "visible" && run(false);
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("online", onVisible);
    return () => {
      set.delete(fn);
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("online", onVisible);
    };
  }, [active, key, run]);

  const data = active && key !== null ? (mem.get(key)?.data as T | undefined) : undefined;
  return {
    data,
    error: data === undefined ? error : null,
    refreshing,
    reload: () => run(true),
    mutate: (next: T) => {
      if (key !== null) {
        setCached(key, next);
        rerender((n) => n + 1);
      }
    },
  };
}
