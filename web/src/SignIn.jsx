import { useState } from 'react'
import { api } from './api.js'

export default function SignIn({ onSignedIn }) {
  const [creating, setCreating] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      onSignedIn(await api(creating ? '/register' : '/login', { email, password }))
    } catch (problem) {
      setError(problem.message)
      setBusy(false)
    }
  }

  return (
    <main className="signin">
      <h1>Campus Help</h1>
      <p className="muted">Ask questions about NAU. An unofficial student project, not run by NAU.</p>
      <form onSubmit={submit}>
        <label>
          Email
          <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
        </label>
        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={creating ? 'new-password' : 'current-password'}
            minLength={8}
            required
          />
        </label>
        {creating && <p className="muted">Use a new password, not your NAU one.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{creating ? 'Create account' : 'Sign in'}</button>
      </form>
      <button className="link" onClick={() => { setCreating(!creating); setError('') }}>
        {creating ? 'I already have an account' : 'Create an account'}
      </button>
    </main>
  )
}
