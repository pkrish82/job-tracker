import { useState } from 'react'
import { Link } from 'react-router'
import type { ApplicationStatus } from '../api/applications'
import type { StatusCount } from '../api/stats'
import { label } from '../format'

const CLOSED: readonly ApplicationStatus[] = ['rejected', 'withdrawn', 'ghosted']

type Props = { rows: StatusCount[]; total: number }

/**
 * Horizontal bars, one series in one color: statuses are categories, not a magnitude
 * ramp. Values sit at the bar tips; hover/focus adds the share of total. Each row
 * links to the list filtered by that status. The table below carries every value too.
 */
export function StatusBars({ rows, total }: Props) {
  const [active, setActive] = useState<ApplicationStatus | null>(null)
  const max = Math.max(1, ...rows.map((r) => r.count))
  const groups = [
    { title: 'In progress', rows: rows.filter((r) => !CLOSED.includes(r.status)) },
    { title: 'Closed', rows: rows.filter((r) => CLOSED.includes(r.status)) },
  ]

  return (
    <figure className="viz">
      {groups.map((group) => (
        <div key={group.title} className="viz-group">
          <div className="viz-group-title">{group.title}</div>
          {group.rows.map((r) => {
            const share = total ? Math.round((r.count / total) * 100) : 0
            return (
              <Link
                key={r.status}
                to={`/?status=${r.status}`}
                className={`viz-row${active === r.status ? ' is-active' : ''}`}
                aria-label={`${label(r.status)}: ${r.count} (${share}% of all). Show these applications.`}
                onPointerEnter={() => setActive(r.status)}
                onPointerLeave={() => setActive(null)}
                onFocus={() => setActive(r.status)}
                onBlur={() => setActive(null)}
              >
                <span className="viz-label">{label(r.status)}</span>
                <span className="viz-track">
                  {r.count > 0 && (
                    <span className="viz-bar" style={{ width: `${(r.count / max) * 100}%` }} />
                  )}
                  <span className="viz-value">{r.count}</span>
                  {active === r.status && (
                    <span className="viz-tooltip" role="tooltip">
                      <strong>{r.count}</strong> {r.count === 1 ? 'application' : 'applications'}
                      <span className="muted"> · {share}% of all</span>
                    </span>
                  )}
                </span>
              </Link>
            )
          })}
        </div>
      ))}
      <details className="viz-table">
        <summary>Show as table</summary>
        <table>
          <thead>
            <tr>
              <th>Status</th>
              <th className="num">Applications</th>
              <th className="num">Share</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.status}>
                <td>{label(r.status)}</td>
                <td className="num">{r.count}</td>
                <td className="num">{total ? Math.round((r.count / total) * 100) : 0}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  )
}
