import { useNavigate } from 'react-router'
import { useLogout, useMe } from '../api/auth'
import { useHealth } from '../api/health'

export function HomePage() {
  const me = useMe()
  const health = useHealth()
  const logout = useLogout()
  const navigate = useNavigate()

  const onLogout = () => logout.mutate(undefined, { onSettled: () => navigate('/login') })

  return (
    <main>
      <header className="topbar">
        <h1>JobTrack</h1>
        <span>
          {me.data?.email}{' '}
          <button type="button" onClick={onLogout} disabled={logout.isPending}>
            Sign out
          </button>
        </span>
      </header>
      <p>
        API status:{' '}
        {health.isPending && <span>checking…</span>}
        {health.isError && <span className="error">unreachable ({health.error.message})</span>}
        {health.isSuccess && <span className="ok">{health.data.status}</span>}
      </p>
    </main>
  )
}
