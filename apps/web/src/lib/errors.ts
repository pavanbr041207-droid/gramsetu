// Small helpers to read the backend's stable error code and params from an ApiError.
// Written with a structural cast so it compiles before and after the api.ts merge.
export function errorCode(e: unknown): string | undefined {
  const c = (e as { code?: unknown } | null)?.code;
  return typeof c === 'string' ? c : undefined;
}
export function errorSeconds(e: unknown): number | undefined {
  const s = (e as { params?: { retry_after_seconds?: unknown } } | null)?.params?.retry_after_seconds;
  return typeof s === 'number' && s > 0 ? Math.ceil(s) : undefined;
}
