import { useEffect, useState } from 'react'
import { api } from './api.js'
import SignIn from './SignIn.jsx'
import Chat from './Chat.jsx'

export default function App() {
  const [user, setUser] = useState(undefined) // undefined: still checking

  useEffect(() => {
    api('/me').then(setUser).catch(() => setUser(null))
  }, [])

  if (user === undefined) return <p className="center">Loading…</p>
  if (!user) return <SignIn onSignedIn={setUser} />
  return <Chat user={user} onSignedOut={() => setUser(null)} />
}
