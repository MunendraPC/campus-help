// One place for talking to the server. The sign-in cookie is sent automatically.
export async function api(path, body) {
  const options = body === undefined
    ? {}
    : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
  const response = await fetch(`/api${path}`, options)
  if (response.status === 204) return null
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    // FastAPI sends a string for our errors and a list for failed validation.
    const detail = typeof data.detail === 'string' ? data.detail : 'Please check what you typed.'
    throw Object.assign(new Error(detail), { status: response.status })
  }
  return data
}
