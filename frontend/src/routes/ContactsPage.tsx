import { zodResolver } from '@hookform/resolvers/zod'
import { type FormEvent, useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { useCompanies } from '../api/companies'
import {
  type Contact,
  useContacts,
  useCreateContact,
  useDeleteContact,
  useUpdateContact,
} from '../api/contacts'
import { Pagination } from '../components/Pagination'
import { HTTP_URL_MESSAGE, OPTIONAL_HTTP_URL } from '../format'

const PAGE_SIZE = 20

const contactSchema = z.object({
  name: z.string().trim().min(1, 'Enter a name').max(200),
  company_id: z.string(),
  title: z.string().trim().max(200),
  email: z
    .string()
    .trim()
    .refine((v) => !v || z.email().safeParse(v).success, 'Enter a valid email'),
  linkedin_url: z
    .string()
    .trim()
    .max(2048)
    .regex(OPTIONAL_HTTP_URL, HTTP_URL_MESSAGE),
  notes: z.string().trim().max(10_000),
})

type ContactValues = z.infer<typeof contactSchema>

const toBody = (v: ContactValues) => ({
  name: v.name.trim(),
  company_id: v.company_id || null,
  title: v.title.trim() || null,
  email: v.email.trim() || null,
  linkedin_url: v.linkedin_url.trim() || null,
  notes: v.notes.trim() || null,
})

export function ContactsPage() {
  const [page, setPage] = useState(1)
  const [query, setQuery] = useState('')
  const [q, setQ] = useState<string | undefined>()
  const [companyId, setCompanyId] = useState('')
  const [editing, setEditing] = useState<string | null>(null)
  const contacts = useContacts({
    q,
    company_id: companyId || undefined,
    page,
    page_size: PAGE_SIZE,
  })
  const companies = useCompanies({ page_size: 100 })
  const remove = useDeleteContact()
  const filtered = Boolean(q || companyId)

  const onSearch = (event: FormEvent) => {
    event.preventDefault()
    setQ(query.trim() || undefined)
    setPage(1)
  }

  const onDelete = (contact: Contact) => {
    if (window.confirm(`Delete “${contact.name}”?`)) {
      remove.mutate(contact.id)
    }
  }

  return (
    <>
      <h1>Contacts</h1>

      <ContactForm submitLabel="Add contact" />

      <div className="filters">
        <form onSubmit={onSearch} role="search">
          <input
            type="search"
            placeholder="Search name, title, email"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search contacts"
          />
        </form>
        <select
          aria-label="Company"
          value={companyId}
          onChange={(e) => {
            setCompanyId(e.target.value)
            setPage(1)
          }}
        >
          <option value="">Any company</option>
          {companies.data?.items.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </div>

      {remove.isError && <p className="error">{remove.error.message}</p>}
      {contacts.isPending && <p>Loading…</p>}
      {contacts.isError && <p className="error">{contacts.error.message}</p>}
      {contacts.data?.total === 0 && (
        <p className="muted">{filtered ? 'No contacts match.' : 'No contacts yet.'}</p>
      )}
      {contacts.data && contacts.data.total > 0 && (
        <>
          <ul className="company-list">
            {contacts.data.items.map((c) =>
              editing === c.id ? (
                <li key={c.id}>
                  <ContactForm contact={c} submitLabel="Save" onDone={() => setEditing(null)} />
                </li>
              ) : (
                <li key={c.id}>
                  <div>
                    <strong>{c.name}</strong>
                    <ContactDetails contact={c} />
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
            page={contacts.data.page}
            pageSize={contacts.data.page_size}
            total={contacts.data.total}
            onPage={setPage}
          />
        </>
      )}
    </>
  )
}

/** Title, company, and links for one contact. Also used on the application page. */
export function ContactDetails({ contact: c }: { contact: Contact }) {
  const role = [c.title, c.company?.name].filter(Boolean).join(' · ')
  return (
    <>
      {role && <div className="muted">{role}</div>}
      {(c.email || c.linkedin_url) && (
        <div className="actions">
          {c.email && <a href={`mailto:${c.email}`}>{c.email}</a>}
          {c.linkedin_url && (
            <a href={c.linkedin_url} target="_blank" rel="noreferrer">
              LinkedIn
            </a>
          )}
        </div>
      )}
    </>
  )
}

type ContactFormProps = {
  contact?: Contact
  submitLabel: string
  onDone?: () => void
}

function ContactForm({ contact, submitLabel, onDone }: ContactFormProps) {
  const companies = useCompanies({ page_size: 100 })
  const create = useCreateContact()
  const update = useUpdateContact()
  const save = contact ? update : create

  const form = useForm<ContactValues>({
    resolver: zodResolver(contactSchema),
    defaultValues: {
      name: contact?.name ?? '',
      company_id: contact?.company?.id ?? '',
      title: contact?.title ?? '',
      email: contact?.email ?? '',
      linkedin_url: contact?.linkedin_url ?? '',
      notes: contact?.notes ?? '',
    },
  })
  const { errors, isSubmitting } = form.formState

  const onSubmit = form.handleSubmit(async (values) => {
    if (contact) {
      await update.mutateAsync({ id: contact.id, body: toBody(values) })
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
        Company
        <select {...form.register('company_id')}>
          <option value="">—</option>
          {companies.data?.items.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Title
        <input {...form.register('title')} />
      </label>
      <label>
        Email
        <input type="email" {...form.register('email')} />
        {errors.email && <small className="error">{errors.email.message}</small>}
      </label>
      <label>
        LinkedIn URL
        <input type="url" {...form.register('linkedin_url')} />
        {errors.linkedin_url && <small className="error">{errors.linkedin_url.message}</small>}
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
