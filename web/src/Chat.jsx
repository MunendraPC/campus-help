import { useEffect, useRef, useState } from 'react'
import { api } from './api.js'

const EXAMPLES = [
  'How do I apply for on-campus housing?',
  'How much is a student parking permit?',
  'Where do I find on-campus job postings?',
]

export default function Chat({ user, onSignedOut }) {
  const [conversations, setConversations] = useState([])
  const [currentId, setCurrentId] = useState(null) // null: a new chat
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [waiting, setWaiting] = useState('') // the question being answered
  const [error, setError] = useState('')
  const end = useRef(null)

  function fail(problem) {
    if (problem.status === 401) onSignedOut()
    else setError(problem.message)
  }

  useEffect(() => {
    api('/conversations').then(setConversations).catch(fail)
  }, [])

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, waiting])

  async function open(id) {
    setError('')
    setCurrentId(id)
    setMessages([])
    if (id !== null) api(`/conversations/${id}`).then(setMessages).catch(fail)
  }

  async function ask(question) {
    if (question.trim().length < 3 || waiting) return
    setError('')
    setDraft('')
    setWaiting(question)
    try {
      const data = await api('/ask', { question, conversation_id: currentId })
      setMessages((earlier) => [...earlier, data.message])
      setCurrentId(data.conversation_id)
      setConversations(await api('/conversations'))
    } catch (problem) {
      setDraft(question) // so it can be sent again
      fail(problem)
    } finally {
      setWaiting('')
    }
  }

  async function signOut() {
    await api('/logout', {}).catch(() => {})
    onSignedOut()
  }

  return (
    <div className="layout">
      <aside>
        <strong>Campus Help</strong>
        {/* Switching chats while waiting would put the answer in the wrong one. */}
        <button onClick={() => open(null)} disabled={!!waiting}>+ New chat</button>
        <nav aria-label="Past conversations">
          {conversations.map((c) => (
            <button key={c.id} className={c.id === currentId ? 'active' : ''} onClick={() => open(c.id)} disabled={!!waiting}>
              {c.title}
            </button>
          ))}
        </nav>
        <span className="muted email">{user.email}</span>
        <button className="link" onClick={signOut}>Sign out</button>
      </aside>

      <main>
        <div className="messages" aria-live="polite">
          {messages.length === 0 && !waiting && currentId === null && (
            <div className="welcome">
              <h2>What do you want to know?</h2>
              {EXAMPLES.map((example) => <button key={example} onClick={() => ask(example)}>{example}</button>)}
            </div>
          )}
          {messages.map((m) => (
            <article key={m.id}>
              <p className="question">{m.question}</p>
              <div className="answer">
                <p>{m.answer}</p>
                {m.sources.length > 0 && (
                  <>
                    <ul>
                      {m.sources.map((s) => (
                        <li key={s.url}><a href={s.url} target="_blank" rel="noreferrer">{s.title}</a></li>
                      ))}
                    </ul>
                    <p className="warning">This can be wrong. Check the linked page before you act on it.</p>
                  </>
                )}
              </div>
            </article>
          ))}
          {waiting && (
            <article>
              <p className="question">{waiting}</p>
              <p className="answer muted">Reading NAU pages… this can take half a minute.</p>
            </article>
          )}
          {error && <p className="error" role="alert">{error}</p>}
          <div ref={end} />
        </div>
        <form className="composer" onSubmit={(e) => { e.preventDefault(); ask(draft) }}>
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Ask about housing, parking, dates…"
            aria-label="Your question"
            maxLength={300}
          />
          <button className="primary" disabled={!!waiting || draft.trim().length < 3}>Ask</button>
        </form>
      </main>
    </div>
  )
}
