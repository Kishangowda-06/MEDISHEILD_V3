// Thin fetch wrapper. The token lives in sessionStorage (per tab) and is sent as a Bearer header.
const KEY = 'medshield.token'
export const getToken = () => { try { return sessionStorage.getItem(KEY) } catch { return null } }
export const setToken = (t) => { try { t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY) } catch {} }

let onUnauthorized = () => {}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn }

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status }
}

function detailText(d) {
  if (!d) return 'Something went wrong.'
  if (typeof d === 'string') return d
  if (Array.isArray(d)) return d.map((e) => (e.msg || '').replace(/^Value error, /, '') + (e.loc ? ` (${e.loc.filter((x) => x !== 'body').join('.')})` : '')).join('; ')
  return JSON.stringify(d)
}

async function raw(path, { method = 'GET', body, form, auth = true, token } = {}) {
  const headers = {}
  const t = token || getToken()
  if (auth && t) headers.Authorization = `Bearer ${t}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  let res
  try { res = await fetch(`/api${path}`, { method, headers, body: payload }) }
  catch { throw new ApiError('Cannot reach the MedShield server. Is it running?', 0) }
  if (res.status === 401 && auth && t && !token && !path.startsWith('/auth/login')) onUnauthorized()
  return res
}

export async function api(path, opts) {
  const res = await raw(path, opts)
  let data = null
  try { data = await res.json() } catch {}
  if (!res.ok) throw new ApiError(detailText(data && data.detail), res.status)
  return data
}

// Download a protected file as a Blob (the server enforces consent and integrity checks).
export async function fetchBlob(path) {
  const res = await raw(path)
  if (!res.ok) {
    let d = null
    try { d = await res.json() } catch {}
    throw new ApiError(detailText(d && d.detail), res.status)
  }
  return res.blob()
}

export function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 5000)
}
export function openBlob(blob) {
  const url = URL.createObjectURL(blob)
  window.open(url, '_blank', 'noopener')
  setTimeout(() => URL.revokeObjectURL(url), 60000)
}
