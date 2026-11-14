/**
 * A small per-client token bucket for /ask. Every browser request reaches the backend from the
 * web server, so the backend's own per-address throttle cannot tell visitors apart; this does.
 */
export class TokenBucket {
  private readonly buckets = new Map<string, { tokens: number; updated: number }>();

  constructor(
    private readonly perMinute: number,
    private readonly now: () => number = Date.now,
  ) {}

  /** Seconds to wait before the next request is allowed; 0 means it may go now. */
  take(client: string): number {
    const now = this.now();
    const refillPerMs = this.perMinute / 60_000;
    const bucket = this.buckets.get(client) ?? { tokens: this.perMinute, updated: now };
    bucket.tokens = Math.min(this.perMinute, bucket.tokens + (now - bucket.updated) * refillPerMs);
    bucket.updated = now;
    if (bucket.tokens >= 1) {
      bucket.tokens -= 1;
      this.buckets.set(client, bucket);
      this.prune(now);
      return 0;
    }
    this.buckets.set(client, bucket);
    return Math.ceil((1 - bucket.tokens) / refillPerMs / 1000);
  }

  private prune(now: number): void {
    if (this.buckets.size < 10_000) return;
    for (const [key, bucket] of this.buckets) {
      if (now - bucket.updated > 120_000) this.buckets.delete(key);
    }
  }
}
