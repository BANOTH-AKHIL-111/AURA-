export class ApiError extends Error {
  constructor(status, message, code) {
    super(message)
    this.status = status
    this.code = code
  }
}

export async function api(path, options = {}) {
  const { token, body, method = 'GET', key } = options
  const headers = { Accept: 'application/json' }
  if (token) headers.Authorization = 'Bearer ' + token
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (key) headers['Idempotency-Key'] = key
  const response = await fetch('/api' + path, { method, headers, body: JSON.stringify(body) })
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) throw new ApiError(response.status,
    payload.error?.message || 'The request could not be completed.', payload.error?.code)
  return payload
}

export function query(values) {
  const search = new URLSearchParams(Object.entries(values).filter(([, value]) => value !== '' && value != null))
  return search.size ? '?' + search.toString() : ''
}
