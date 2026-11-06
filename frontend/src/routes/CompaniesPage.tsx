import { zodResolver } from '@hookform/resolvers/zod'
import { type FormEvent, useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import {
  type Company,
  useCompanies,
  useCreateCompany,
  useDeleteCompany,
  useUpdateCompany,
} from '../api/companies'
import { Pagination } from '../components/Pagination'
import { HTTP_URL_MESSAGE, OPTIONAL_HTTP_URL } from '../format'

const PAGE_SIZE = 20

const companySchema = z.object({
  name: z.string().trim().min(1, 'Enter a name').max(200),
  website: z.string().trim().max(2048).regex(OPTIONAL_HTTP_URL, HTTP_URL_MESSAGE),
  notes: z.string().trim().max(10_000),
})

type CompanyValues = z.infer<typeof companySchema>

const toBody = (v: CompanyValues) => ({
  name: v.name.trim(),
  website: v.website.trim() || null,
  notes: v.notes.trim() || null,
})

export function CompaniesPage() {
  const [page, setPage] = useState(1)
  const [query, setQuery] = useState('')
  const [q, setQ] = useState<string | undefined>()
  const [editing, setEditing] = useState<string | null>(null)
  const companies = useCompanies({ q, page, page_size: PAGE_SIZE })
  const remove = useDeleteCompany()

  const onSearch = (event: FormEvent) => {
    event.preventDefault()
    setQ(query.trim() || undefined)
    setPage(1)
  }

  const onDelete = (company: Company) => {
    if (window.confirm(`Delete “${company.name}”?`)) {
      remove.mutate(company.id)
    }
  }

  return (
    <>
      <h1>Companies</h1>

      <CompanyForm submitLabel="Add company" />

      <form className="filters" onSubmit={onSearch} role="search">
        <input
          type="search"
          placeholder="Search companies"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Search companies"
        />
      </form>

      {remove.isError && <p className="error">{remove.error.message}</p>}
      {companies.isPending && <p>Loading…</p>}
      {companies.isError && <p className="error">{companies.error.message}</p>}
      {companies.data && companies.data.total === 0 && (
        <p className="muted">{q ? 'No companies match.' : 'No companies yet.'}</p>
      )}
      {companies.data && companies.data.total > 0 && (
        <>
          <ul className="company-list">
            {companies.data.items.map((c) =>
              editing === c.id ? (
                <li key={c.id}>
                  <CompanyForm
                    company={c}
                    submitLabel="Save"
                    onDone={() => setEditing(null)}
                  />
                </li>
              ) : (
                <li key={c.id}>
                  <div>
                    <strong>{c.name}</strong>
                    {c.website && (
                      <>
                        {' · '}
                        <a href={c.website} target="_blank" rel="noreferrer">
                          {c.website}
                        </a>
                      </>
                    )}
                    {c.notes && <p className="muted">{c.notes}</p>}
                  </div>
                  <div className="actions">
                    <button type="button" onClick={() => setEditing(c.id)}>
                      Edit
                    </button>
                    <button
                      type="button"
                      className="danger"
                      onClick={() => onDelete(c)}
                      disabled={remove.isPending}
                    >
                      Delete
                    </button>
                  </div>
                </li>
              ),
            )}
          </ul>
          <Pagination
            page={companies.data.page}
            pageSize={companies.data.page_size}
            total={companies.data.total}
            onPage={setPage}
          />
        </>
      )}
    </>
  )
}

type CompanyFormProps = {
  company?: Company
  submitLabel: string
  onDone?: () => void
}

function CompanyForm({ company, submitLabel, onDone }: CompanyFormProps) {
  const create = useCreateCompany()
  const update = useUpdateCompany()
  const save = company ? update : create

  const form = useForm<CompanyValues>({
    resolver: zodResolver(companySchema),
    defaultValues: {
      name: company?.name ?? '',
      website: company?.website ?? '',
      notes: company?.notes ?? '',
    },
  })
  const { errors, isSubmitting } = form.formState

  const onSubmit = form.handleSubmit(async (values) => {
    if (company) {
      await update.mutateAsync({ id: company.id, body: toBody(values) })
    } else {
      await create.mutateAsync(toBody(values))
      form.reset()
    }
    onDone?.()
  })

  return (
    <form className="company-form" onSubmit={onSubmit} noValidate>
      <label>
        Name
        <input {...form.register('name')} />
        {errors.name && <small className="error">{errors.name.message}</small>}
      </label>
      <label>
        Website
        <input type="url" {...form.register('website')} />
        {errors.website && <small className="error">{errors.website.message}</small>}
      </label>
      <label className="wide">
        Notes
        <textarea rows={2} {...form.register('notes')} />
      </label>
      {save.isError && <p className="error wide">{save.error.message}</p>}
      <div className="actions wide">
        <button type="submit" disabled={isSubmitting}>
          {submitLabel}
        </button>
        {onDone && (
          <button type="button" onClick={onDone}>
            Cancel
          </button>
        )}
      </div>
    </form>
  )
}
