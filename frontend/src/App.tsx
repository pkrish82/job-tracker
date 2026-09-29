import { useHealth } from './api/health'

function App() {
  const health = useHealth()

  return (
    <main>
      <h1>JobTrack</h1>
      <p>
        API status:{' '}
        {health.isPending && <span>checking…</span>}
        {health.isError && <span className="error">unreachable ({health.error.message})</span>}
        {health.isSuccess && <span className="ok">{health.data.status}</span>}
      </p>
    </main>
  )
}

export default App
