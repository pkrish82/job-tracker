import { useQueries } from '@tanstack/react-query'
import { Link } from 'react-router'
import { type Application, type ApplicationStatus, STATUSES, useChangeStatus } from '../api/applications'
import { api, unwrap } from '../api/client'
import { label } from '../format'

const PER_COLUMN = 100

/** Active applications grouped by status, one request per column. */
export function BoardPage() {
  const columns = useQueries({
    queries: STATUSES.map((status) => {
      const query = { status, page_size: PER_COLUMN, sort: '-updated_at' as const }
      return {
        // Same key shape as useApplications, so status changes refresh the board.
        queryKey: ['applications', 'list', query],
        queryFn: () => unwrap(api.GET('/applications', { params: { query } })),
      }
    }),
  })
  const changeStatus = useChangeStatus()

  return (
    <>
      <div className="page-header">
        <h1>Board</h1>
        <Link to="/">List view</Link>
      </div>
      {changeStatus.isError && <p className="error">{changeStatus.error.message}</p>}
      <div className="board">
        {STATUSES.map((status, i) => {
          const column = columns[i]
          return (
            <section key={status} className="board-column" aria-label={label(status)}>
              <h2>
                {label(status)} <span className="muted">{column.data?.total ?? ''}</span>
              </h2>
              {column.isPending && <p className="muted">Loading…</p>}
              {column.isError && <p className="error">{column.error.message}</p>}
              {column.data?.items.map((a) => (
                <Card
                  key={a.id}
                  application={a}
                  disabled={changeStatus.isPending}
                  onMove={(to) => changeStatus.mutate({ id: a.id, body: { to_status: to } })}
                />
              ))}
              {column.data && column.data.total > column.data.items.length && (
                <Link className="muted" to={`/?status=${status}`}>
                  +{column.data.total - column.data.items.length} more
                </Link>
              )}
            </section>
          )
        })}
      </div>
    </>
  )
}

type CardProps = {
  application: Application
  disabled: boolean
  onMove: (status: ApplicationStatus) => void
}

function Card({ application: a, disabled, onMove }: CardProps) {
  return (
    <article className="card">
      <Link to={`/applications/${a.id}`}>{a.role_title}</Link>
      <div className="muted">{a.company.name}</div>
      <select
        aria-label={`Move ${a.role_title} to`}
        value=""
        disabled={disabled}
        onChange={(e) => onMove(e.target.value as ApplicationStatus)}
      >
        <option value="" disabled>
          Move to…
        </option>
        {STATUSES.filter((s) => s !== a.status).map((s) => (
          <option key={s} value={s}>
            {label(s)}
          </option>
        ))}
      </select>
    </article>
  )
}
