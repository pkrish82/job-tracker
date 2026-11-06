import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useParams } from 'react-router'
import { z } from 'zod'
import {
  type AppEvent,
  type Application,
  MANUAL_EVENT_KINDS,
  STATUSES,
  useAddEvent,
  useApplication,
  useChangeStatus,
  useEvents,
} from '../api/applications'
import { useContacts } from '../api/contacts'
import { useDocuments } from '../api/documents'
import { DocumentList, DocumentUploadForm } from '../components/Documents'
import { Pagination } from '../components/Pagination'
import { TagEditor } from '../components/TagEditor'
import { formatDate, formatDateTime, formatSalary, fromDateInput, label } from '../format'
import { ContactDetails } from './ContactsPage'

export function ApplicationDetailPage() {
  const { id } = useParams()
  const application = useApplication(id)

  if (application.isPending) {
    return <p>Loading…</p>
  }
  if (application.isError) {
    return (
      <p className="error">
        {application.error.message}. <Link to="/">Back to applications</Link>
      </p>
    )
  }
  const a = application.data
  return (
    <div className="stack">
      <div className="page-header">
        <div>
          <h1>{a.role_title}</h1>
          <p className="muted">
            {a.company.name}
            {a.archived_at && <> · Archived {formatDate(a.archived_at)}</>}
          </p>
        </div>
        <div className="actions">
          <Link className="button" to={`/applications/${a.id}/edit`}>
            Edit
          </Link>
          <Link to="/">Back to list</Link>
        </div>
      </div>

      <dl className="facts">
        <dt>Status</dt>
        <dd>
          <span className={`status status-${a.status}`}>{label(a.status)}</span>
        </dd>
        <dt>Applied</dt>
        <dd>{formatDate(a.applied_at)}</dd>
        <dt>Location</dt>
        <dd>{[a.location, a.work_mode && label(a.work_mode)].filter(Boolean).join(' · ') || '—'}</dd>
        <dt>Salary</dt>
        <dd>{formatSalary(a.salary_min, a.salary_max, a.currency)}</dd>
        <dt>Source</dt>
        <dd>{a.source ? label(a.source) : '—'}</dd>
        <dt>Posting</dt>
        <dd>
          {a.job_url ? (
            <a href={a.job_url} target="_blank" rel="noreferrer">
              Open
            </a>
          ) : (
            '—'
          )}
        </dd>
      </dl>

      <div className="panels">
        <StatusChanger key={a.status} application={a} />
        <AddEventForm applicationId={a.id} />
        <TagEditor application={a} />
      </div>

      <CompanyContacts companyId={a.company.id} companyName={a.company.name} />

      <ApplicationDocuments applicationId={a.id} />

      <Timeline applicationId={a.id} />
    </div>
  )
}

function ApplicationDocuments({ applicationId }: { applicationId: string }) {
  const documents = useDocuments({ application_id: applicationId, page_size: 100 })

  return (
    <section>
      <h2>Documents</h2>
      <DocumentUploadForm applicationId={applicationId} />
      {documents.isError && <p className="error">{documents.error.message}</p>}
      {documents.data?.total === 0 && <p className="muted">None yet.</p>}
      {documents.data && documents.data.total > 0 && (
        <DocumentList documents={documents.data.items} />
      )}
    </section>
  )
}

function CompanyContacts({ companyId, companyName }: { companyId: string; companyName: string }) {
  const contacts = useContacts({ company_id: companyId, page_size: 100 })

  return (
    <section>
      <h2>Contacts at {companyName}</h2>
      {contacts.isError && <p className="error">{contacts.error.message}</p>}
      {contacts.data?.total === 0 && (
        <p className="muted">
          None yet. <Link to="/contacts">Add a contact</Link>.
        </p>
      )}
      {contacts.data && contacts.data.total > 0 && (
        <ul className="company-list">
          {contacts.data.items.map((c) => (
            <li key={c.id}>
              <div>
                <strong>{c.name}</strong>
                <ContactDetails contact={c} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

const statusSchema = z.object({
  to_status: z.enum(STATUSES),
  on: z.string(),
  summary: z.string().trim().max(10_000),
})

type StatusValues = z.infer<typeof statusSchema>

function StatusChanger({ application }: { application: Application }) {
  const changeStatus = useChangeStatus()
  const options = STATUSES.filter((s) => s !== application.status)
  const form = useForm<StatusValues>({
    resolver: zodResolver(statusSchema),
    defaultValues: { to_status: options[0], on: '', summary: '' },
  })

  const onSubmit = form.handleSubmit(async (values) => {
    await changeStatus.mutateAsync({
      id: application.id,
      body: {
        to_status: values.to_status,
        occurred_at: fromDateInput(values.on), // blank = now
        summary: values.summary.trim() || null,
      },
    })
  })

  return (
    <form className="panel" onSubmit={onSubmit} noValidate>
      <h2>Change status</h2>
      <label>
        New status
        <select {...form.register('to_status')}>
          {options.map((s) => (
            <option key={s} value={s}>
              {label(s)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Date <small className="muted">(blank = now)</small>
        <input type="date" {...form.register('on')} />
      </label>
      <label>
        Note <small className="muted">(optional)</small>
        <input {...form.register('summary')} />
      </label>
      {changeStatus.isError && <p className="error">{changeStatus.error.message}</p>}
      <button type="submit" disabled={form.formState.isSubmitting}>
        Update status
      </button>
    </form>
  )
}

const eventSchema = z.object({
  kind: z.enum(MANUAL_EVENT_KINDS),
  on: z.string(),
  summary: z.string().trim().min(1, 'Describe what happened').max(10_000),
})

type EventValues = z.infer<typeof eventSchema>

function AddEventForm({ applicationId }: { applicationId: string }) {
  const addEvent = useAddEvent()
  const form = useForm<EventValues>({
    resolver: zodResolver(eventSchema),
    defaultValues: { kind: 'note', on: '', summary: '' },
  })
  const { errors, isSubmitting } = form.formState

  const onSubmit = form.handleSubmit(async (values) => {
    await addEvent.mutateAsync({
      id: applicationId,
      body: {
        kind: values.kind,
        occurred_at: fromDateInput(values.on),
        summary: values.summary.trim(),
      },
    })
    form.reset()
  })

  return (
    <form className="panel" onSubmit={onSubmit} noValidate>
      <h2>Add to timeline</h2>
      <label>
        Type
        <select {...form.register('kind')}>
          {MANUAL_EVENT_KINDS.map((k) => (
            <option key={k} value={k}>
              {label(k)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Date <small className="muted">(blank = now)</small>
        <input type="date" {...form.register('on')} />
      </label>
      <label>
        What happened
        <input {...form.register('summary')} />
        {errors.summary && <small className="error">{errors.summary.message}</small>}
      </label>
      {addEvent.isError && <p className="error">{addEvent.error.message}</p>}
      <button type="submit" disabled={isSubmitting}>
        Add
      </button>
    </form>
  )
}

function Timeline({ applicationId }: { applicationId: string }) {
  const [page, setPage] = useState(1)
  const events = useEvents(applicationId, page)

  return (
    <section>
      <h2>Timeline</h2>
      {events.isPending && <p>Loading…</p>}
      {events.isError && <p className="error">{events.error.message}</p>}
      {events.data?.total === 0 && <p className="muted">Nothing yet.</p>}
      {events.data && events.data.total > 0 && (
        <>
          <ol className="timeline">
            {events.data.items.map((e) => (
              <li key={e.id}>
                <time dateTime={e.occurred_at}>{formatDateTime(e.occurred_at)}</time>
                <div>
                  <strong>{describe(e)}</strong>
                  {e.summary && <p>{e.summary}</p>}
                </div>
              </li>
            ))}
          </ol>
          <Pagination
            page={events.data.page}
            pageSize={events.data.page_size}
            total={events.data.total}
            onPage={setPage}
          />
        </>
      )}
    </section>
  )
}

function describe(e: AppEvent): string {
  if (e.kind === 'status_change' && e.from_status && e.to_status) {
    return `${label(e.from_status)} → ${label(e.to_status)}`
  }
  return label(e.kind)
}
