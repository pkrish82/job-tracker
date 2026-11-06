import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, useNavigate, useParams } from 'react-router'
import { z } from 'zod'
import {
  type Application,
  type ApplicationCreate,
  SOURCES,
  WORK_MODES,
  useApplication,
  useCreateApplication,
  useDeleteApplication,
  useUpdateApplication,
} from '../api/applications'
import { useCompanies } from '../api/companies'
import {
  formatDate,
  fromDateInput,
  HTTP_URL_MESSAGE,
  label,
  OPTIONAL_HTTP_URL,
  toDateInput,
} from '../format'

// Form values are the raw input strings; toBody() converts them for the API.
const formSchema = z
  .object({
    company_id: z.string().min(1, 'Choose a company'),
    role_title: z.string().trim().min(1, 'Enter the role title').max(200),
    location: z.string().trim().max(200),
    work_mode: z.enum(['', ...WORK_MODES]),
    source: z.enum(['', ...SOURCES]),
    job_url: z.string().trim().max(2048).regex(OPTIONAL_HTTP_URL, HTTP_URL_MESSAGE),
    salary_min: z.string().trim().regex(/^\d*$/, 'Whole number'),
    salary_max: z.string().trim().regex(/^\d*$/, 'Whole number'),
    currency: z
      .string()
      .trim()
      .regex(/^([A-Za-z]{3})?$/, 'Three-letter code, e.g. USD'),
    applied_on: z.string(),
  })
  .refine(
    (v) => !v.salary_min || !v.salary_max || Number(v.salary_min) <= Number(v.salary_max),
    { path: ['salary_max'], message: 'Must be at least the minimum' },
  )

type FormValues = z.infer<typeof formSchema>

const orNull = (value: string) => value.trim() || null
const numberOrNull = (value: string) => (value.trim() ? Number(value) : null)

function toBody(v: FormValues): ApplicationCreate {
  return {
    company_id: v.company_id,
    role_title: v.role_title.trim(),
    location: orNull(v.location),
    work_mode: v.work_mode || null,
    source: v.source || null,
    job_url: orNull(v.job_url),
    salary_min: numberOrNull(v.salary_min),
    salary_max: numberOrNull(v.salary_max),
    currency: orNull(v.currency)?.toUpperCase() ?? null,
    applied_at: fromDateInput(v.applied_on),
  }
}

function toValues(a?: Application): FormValues {
  return {
    company_id: a?.company.id ?? '',
    role_title: a?.role_title ?? '',
    location: a?.location ?? '',
    work_mode: a?.work_mode ?? '',
    source: a?.source ?? '',
    job_url: a?.job_url ?? '',
    salary_min: a?.salary_min?.toString() ?? '',
    salary_max: a?.salary_max?.toString() ?? '',
    currency: a?.currency ?? '',
    applied_on: toDateInput(a?.applied_at),
  }
}

/** Create (`/applications/new`) or edit (`/applications/:id/edit`) an application. */
export function ApplicationFormPage() {
  const { id } = useParams()
  const application = useApplication(id)

  if (id && application.isPending) {
    return <p>Loading…</p>
  }
  if (id && application.isError) {
    return (
      <p className="error">
        {application.error.message}. <Link to="/">Back to applications</Link>
      </p>
    )
  }
  // Keyed so the form re-initialises when switching between applications.
  return <ApplicationForm key={id ?? 'new'} application={application.data} />
}

function ApplicationForm({ application }: { application?: Application }) {
  const navigate = useNavigate()
  const companies = useCompanies({ page_size: 100 })
  const create = useCreateApplication()
  const update = useUpdateApplication()
  const remove = useDeleteApplication()
  const save = application ? update : create

  const form = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: toValues(application),
  })
  const { errors, isSubmitting } = form.formState

  const onSubmit = form.handleSubmit(async (values) => {
    const body = toBody(values)
    const saved = application
      ? await update.mutateAsync({ id: application.id, body })
      : await create.mutateAsync(body)
    navigate(`/applications/${saved.id}`)
  })

  const toggleArchive = () => {
    if (application) {
      update.mutate(
        { id: application.id, body: { archived: application.archived_at === null } },
        { onSuccess: () => navigate(`/applications/${application.id}`) },
      )
    }
  }

  const onDelete = () => {
    if (application && window.confirm(`Delete “${application.role_title}”? This cannot be undone.`)) {
      remove.mutate(application.id, { onSuccess: () => navigate('/') })
    }
  }

  const noCompanies = companies.data?.total === 0

  return (
    <form className="stack" onSubmit={onSubmit} noValidate>
      <div className="page-header">
        <h1>{application ? 'Edit application' : 'New application'}</h1>
        <Link to={application ? `/applications/${application.id}` : '/'}>
          {application ? 'Cancel' : 'Back to list'}
        </Link>
      </div>
      {application && (
        <p className="muted">
          Status: <span className={`status status-${application.status}`}>{label(application.status)}</span>
          {application.archived_at && <> · Archived {formatDate(application.archived_at)}</>}
        </p>
      )}

      <div className="grid">
        <label>
          Company
          <select {...form.register('company_id')}>
            <option value="">Choose…</option>
            {companies.data?.items.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          {noCompanies && (
            <small>
              No companies yet — <Link to="/companies">add one first</Link>.
            </small>
          )}
          {errors.company_id && <small className="error">{errors.company_id.message}</small>}
        </label>

        <label>
          Role title
          <input {...form.register('role_title')} />
          {errors.role_title && <small className="error">{errors.role_title.message}</small>}
        </label>

        <label>
          Location
          <input {...form.register('location')} />
        </label>

        <label>
          Work mode
          <select {...form.register('work_mode')}>
            <option value="">—</option>
            {WORK_MODES.map((m) => (
              <option key={m} value={m}>
                {label(m)}
              </option>
            ))}
          </select>
        </label>

        <label>
          Source
          <select {...form.register('source')}>
            <option value="">—</option>
            {SOURCES.map((s) => (
              <option key={s} value={s}>
                {label(s)}
              </option>
            ))}
          </select>
        </label>

        <label>
          Job posting URL
          <input type="url" {...form.register('job_url')} />
          {errors.job_url && <small className="error">{errors.job_url.message}</small>}
        </label>

        <label>
          Salary min
          <input inputMode="numeric" {...form.register('salary_min')} />
          {errors.salary_min && <small className="error">{errors.salary_min.message}</small>}
        </label>

        <label>
          Salary max
          <input inputMode="numeric" {...form.register('salary_max')} />
          {errors.salary_max && <small className="error">{errors.salary_max.message}</small>}
        </label>

        <label>
          Currency
          <input maxLength={3} placeholder="USD" {...form.register('currency')} />
          {errors.currency && <small className="error">{errors.currency.message}</small>}
        </label>

        <label>
          Applied on
          <input type="date" {...form.register('applied_on')} />
        </label>
      </div>

      {save.isError && <p className="error">{save.error.message}</p>}
      {remove.isError && <p className="error">{remove.error.message}</p>}

      <div className="actions">
        <button type="submit" disabled={isSubmitting}>
          {application ? 'Save changes' : 'Create application'}
        </button>
        {application && (
          <>
            <button type="button" onClick={toggleArchive} disabled={update.isPending}>
              {application.archived_at ? 'Unarchive' : 'Archive'}
            </button>
            <button type="button" className="danger" onClick={onDelete} disabled={remove.isPending}>
              Delete
            </button>
          </>
        )}
      </div>
    </form>
  )
}
