export class ApiError extends Error {
  constructor(public status: number) {
    super(status === 403 ? 'You do not have permission for this action.' : 'The request could not be completed.')
  }
}

const pending = new Set<AbortController>()

export function cancelRequests() {
  pending.forEach((controller) => controller.abort())
  pending.clear()
}

export async function apiRequest<Result>(path: string, options: { token?: string, method?: string, body?: unknown, signal?: AbortSignal } = {}): Promise<Result> {
  if (!/^\/(?:auth|devices|analytics)(?:\/|\?|$)/.test(path)) throw new Error('Invalid API path')
  const controller = new AbortController()
  const abort = () => controller.abort()
  options.signal?.addEventListener('abort', abort, { once: true })
  if (options.signal?.aborted) controller.abort()
  pending.add(controller)
  try {
    const headers: Record<string, string> = {}
    if (options.token) headers.Authorization = `Bearer ${options.token}`
    if (options.body !== undefined) headers['Content-Type'] = 'application/json'
    const response = await fetch(path, {
      method: options.method ?? 'GET', headers, signal: controller.signal, credentials: 'omit', redirect: 'error',
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    })
    if (response.status === 401 && options.token) window.dispatchEvent(new CustomEvent('netpulse:unauthorized', { detail: options.token }))
    if (!response.ok) throw new ApiError(response.status)
    return await response.json() as Result
  } finally {
    pending.delete(controller)
    options.signal?.removeEventListener('abort', abort)
  }
}