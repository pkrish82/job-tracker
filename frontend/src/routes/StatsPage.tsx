import { useStats } from '../api/stats'
import { StatusBars } from '../components/StatusBars'

export function StatsPage() {
  const stats = useStats()

  if (stats.isPending) {
    return <p>Loading…</p>
  }
  if (stats.isError) {
    return <p className="error">{stats.error.message}</p>
  }
  const s = stats.data
  const percent = s.response_rate === null ? '—' : `${Math.round(s.response_rate * 100)}%`
  const days = s.median_days_to_first_response

  return (
    // Hold the previous render while refetching instead of flashing a loader.
    <div className="stack" style={{ opacity: stats.isFetching ? 0.6 : 1 }}>
      <h1>Stats</h1>

      <div className="tiles">
        <Tile label="Applications" value={String(s.total)} note="All time, including archived" />
        <Tile
          label="Response rate"
          value={percent}
          note={s.applied ? `${s.responded} of ${s.applied} applied got a reply` : 'Nothing applied yet'}
        />
        <Tile
          label="Median time to first response"
          value={days === null ? '—' : `${days} ${days === 1 ? 'day' : 'days'}`}
          note="From applying to the first reply"
        />
        <Tile
          label="Gone quiet"
          value={String(s.stale)}
          note={`Open, no activity in ${s.stale_after_days}+ days`}
        />
      </div>

      <section>
        <h2>Applications by status</h2>
        {s.total === 0 ? (
          <p className="muted">No applications yet.</p>
        ) : (
          <StatusBars rows={s.funnel} total={s.total} />
        )}
      </section>

      <p className="muted small">
        A response is the first move to screening, interviewing, offer, or rejected after the
        applied date. Ghosted and withdrawn do not count.
      </p>
    </div>
  )
}

function Tile({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="tile">
      <div className="tile-label">{label}</div>
      <div className="tile-value">{value}</div>
      <div className="tile-note">{note}</div>
    </div>
  )
}
