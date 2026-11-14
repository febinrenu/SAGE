/** A failed API call, carrying the backend's error envelope (or a transport failure). */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly requestId: string | null,
    readonly details: Record<string, unknown> = {},
    readonly retryAfter: number | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }

  /** Reasons the service gave for not being ready, when it gave any. */
  get reasons(): string[] {
    const reasons = this.details.reasons;
    return Array.isArray(reasons) ? reasons.map(String) : [];
  }

  get isNotReady(): boolean {
    return this.status === 503;
  }

  get isRateLimited(): boolean {
    return this.status === 429;
  }

  get isNotFound(): boolean {
    return this.status === 404;
  }

  get isOffline(): boolean {
    return this.status === 0;
  }
}

interface Envelope {
  error?: { code?: string; message?: string; request_id?: string; details?: unknown };
}

export async function toApiError(response: Response): Promise<ApiError> {
  let body: Envelope = {};
  try {
    body = (await response.json()) as Envelope;
  } catch {
    body = {};
  }
  return fromEnvelope(response, body);
}

/** Build the error from an envelope that was already parsed. */
export function fromEnvelope(response: Response, parsed: unknown): ApiError {
  const body: Envelope = parsed && typeof parsed === "object" ? (parsed as Envelope) : {};
  const retry = Number(response.headers.get("retry-after"));
  const details =
    body.error?.details && typeof body.error.details === "object"
      ? (body.error.details as Record<string, unknown>)
      : {};
  return new ApiError(
    response.status,
    body.error?.code ?? `http_${response.status}`,
    body.error?.message ?? response.statusText ?? "The request failed.",
    body.error?.request_id ?? response.headers.get("x-request-id"),
    details,
    Number.isFinite(retry) && retry > 0 ? retry : null,
  );
}

export function offlineError(): ApiError {
  return new ApiError(0, "offline", "The service could not be reached.", null);
}
