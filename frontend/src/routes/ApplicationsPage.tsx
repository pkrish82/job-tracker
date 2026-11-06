import { type FormEvent, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  type ApplicationListParams,
  type ApplicationSort,
  type ApplicationStatus,
  SORTS,
  STATUSES,
  useApplications,
} from '../api/applications'
import { useCompanies } from '../api/companies'
import { useTags } from '../api/tags'
import { Pagination } from '../components/Pagination'
import { formatDate, formatSalary, label } from '../format'

const PAGE_SIZE = 20

/** Filters live in the URL so a filtered list can be bookmarked and survives reloads. */
function paramsFrom(search: URLSearchParams): ApplicationListParams {
  return {
    status: (search.get('status') as ApplicationStatus | null) ?? undefined,
    company_id: search.get('company_id') ?? undefined,
    tag: search.get('tag') ?? undefined,
    q: search.get('q') ?? undefined,
    archived: search.get('archived') === 'true' || undefined,
    sort: (search.get('sort') as ApplicationSort | null) ?? undefined,
    page: Number(search.get('page') ?? 1),
    page_size: PAGE_SIZE,
  }
}

export function ApplicationsPage() {
  const [search, setSearch] = useSearchParams()
  const params = paramsFrom(search)
  const applications = useApplications(params)
  const companies = useCompanies({ page_size: 100 })
  const tags = useTags()
  const [query, setQuery] = useState(params.q ?? '')
  // The API defaults to best match while searching and newest first otherwise.
  const selectedSort =
    params.sort === 'relevance' && !params.q
      ? '-created_at'
      : (params.sort ?? (params.q ? 'relevance' : '-created_at'))

  const update = (changes: Record<string, string | undefined>) => {
    setSearch((current) => {
      const next = new URLSearchParams(current)
      for (const [key, value] of Object.entries(changes)) {
        if (value) {
          next.set(key, value)
        } else {
          next.delete(key)
        }
      }
      if (!('page' in changes)) {
        next.delete('page') // any filter change goes back to page 1
      }
      return next
    })
  }

  const onSearch = (event: FormEvent) => {
    event.preventDefault()
    update({ q: query.trim() || undefined })
  }

  return (
    <>
      <div className="page-header">
        <h1>Applications</h1>
        <Link className="button" to="/applications/new">
          New application
        </Link>
      </div>

      <div className="filters">
        <form onSubmit={onSearch} role="search">
          <input
            type="search"
            placeholder="Search role, company, notes"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search"
          />
        </form>
        <select
          aria-label="Status"
          value={params.status ?? ''}
          onChange={(e) => update({ status: e.target.value })}
        >
          <option value="">Any status</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {label(s)}
            </option>
          ))}
        </select>
        <select
          aria-label="Company"
          value={params.company_id ?? ''}
          onChange={(e) => update({ company_id: e.target.value })}
        >
          <option value="">Any company</option>
          {companies.data?.items.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        <select
          aria-label="Tag"
          value={params.tag ?? ''}
          onChange={(e) => update({ tag: e.target.value })}
        >
          <option value="">Any tag</option>
          {tags.data?.items.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
        <select
          aria-label="Sort"
          value={selectedSort}
          onChange={(e) => update({ sort: e.target.value })}
        >
          {params.q && <option value="relevance">Best match</option>}
          {SORTS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
        <label className="checkbox">
          <input
            type="checkbox"
            checked={params.archived ?? false}
            onChange={(e) => update({ archived: e.target.checked ? 'true' : undefined })}
          />
          Archived
        </label>
      </div>

      {applications.isPending && <p>Loading…</p>}
      {applications.isError && <p className="error">{applications.error.message}</p>}
      {applications.data && applications.data.total === 0 && (
        <p className="muted">
          No applications {search.size > 0 ? 'match these filters' : 'yet'}.
        </p>
      )}
      {applications.data && applications.data.total > 0 && (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Role</th>
                  <th>Company</th>
                  <th>Status</th>
                  <th>Location</th>
                  <th>Salary</th>
                  <th>Applied</th>
                </tr>
              </thead>
              <tbody>
                {applications.data.items.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <Link to={`/applications/${a.id}`}>{a.role_title}</Link>
                      {a.tags.length > 0 && (
                        <div className="tag-list">
                          {a.tags.map((t) => (
                            <span key={t.id} className="tag">
                              {t.name}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                    <td>{a.company.name}</td>
                    <td>
                      <span className={`status status-${a.status}`}>{label(a.status)}</span>
                    </td>
                    <td>
                      {[a.location, a.work_mode && label(a.work_mode)].filter(Boolean).join(' · ') ||
                        '—'}
                    </td>
                    <td>{formatSalary(a.salary_min, a.salary_max, a.currency)}</td>
                    <td>{formatDate(a.applied_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination
            page={applications.data.page}
            pageSize={applications.data.page_size}
            total={applications.data.total}
            onPage={(page) => update({ page: String(page) })}
          />
        </>
      )}
    </>
  )
}
