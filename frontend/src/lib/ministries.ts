export type MinistrySummary = { id: number; title: string; summary: string };
export type MinistryDetail = MinistrySummary & { description: string | null; created_at: string };
