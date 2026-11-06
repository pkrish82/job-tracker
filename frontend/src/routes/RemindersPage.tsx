import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { useApplications } from '../api/applications'
import {
  type Reminder,
  useCompleteReminder,
  useCreateReminder,
  useDeleteReminder,
  useReminders,
} from '../api/reminders'
import { Pagination } from '../components/Pagination'
import { formatDate, fromDateInput } from '../format'

const PAGE_SIZE = 20

const reminderSchema = z.object({
  message: z.string().trim().min(1, 'Say what to do').max(2000),
  due_on: z.string().min(1, 'Choose a date'),
  application_id: z.string(),
})

type ReminderValues = z.infer<typeof reminderSchema>

export function RemindersPage() {
  const [page, setPage] = useState(1)
  const [showCompleted, setShowCompleted] = useState(false)
  const [now] = useState(() => Date.now())
  const reminders = useReminders({
    include_completed: showCompleted || undefined,
    page,
    page_size: PAGE_SIZE,
  })
  const complete = useCompleteReminder()
  const remove = useDeleteReminder()
  const failure = complete.error ?? remove.error

  const onDelete = (reminder: Reminder) => {
    if (window.confirm(`Delete this reminder?\n\n${reminder.message}`)) {
      remove.mutate(reminder.id)
    }
  }

  return (
    <>
      <h1>Reminders</h1>

      <ReminderForm />

      <div className="filters">
        <label className="checkbox">
          <input
            type="checkbox"
            checked={showCompleted}
            onChange={(e) => {
              setShowCompleted(e.target.checked)
              setPage(1)
            }}
          />
          Show completed
        </label>
      </div>

      {failure && <p className="error">{failure.message}</p>}
      {reminders.isPending && <p>Loading…</p>}
      {reminders.isError && <p className="error">{reminders.error.message}</p>}
      {reminders.data?.total === 0 && <p className="muted">Nothing to do.</p>}
      {reminders.data && reminders.data.total > 0 && (
        <>
          <ul className="company-list">
            {reminders.data.items.map((r) => (
              <li key={r.id}>
                <div>
                  <div className={r.completed_at ? 'muted' : undefined}>{r.message}</div>
                  <div className="muted small">
                    <ReminderDue reminder={r} now={now} />
                    {r.application && (
                      <>
                        {' · '}
                        <Link to={`/applications/${r.application.id}`}>
                          {r.application.role_title}
                        </Link>
                      </>
                    )}
                    {r.auto && ' · Automatic'}
                  </div>
                </div>
                <div className="actions">
                  {!r.completed_at && (
                    <button
                      type="button"
                      onClick={() => complete.mutate(r.id)}
                      disabled={complete.isPending}
                    >
                      Done
                    </button>
                  )}
                  <button
                    type="button"
                    className="danger"
                    onClick={() => onDelete(r)}
                    disabled={remove.isPending}
                  >
                    Delete
                  </button>
                </div>
              </li>
            ))}
          </ul>
          <Pagination
            page={reminders.data.page}
            pageSize={reminders.data.page_size}
            total={reminders.data.total}
            onPage={setPage}
          />
        </>
      )}
    </>
  )
}

function ReminderDue({ reminder: r, now }: { reminder: Reminder; now: number }) {
  if (r.completed_at) {
    return <>Completed {formatDate(r.completed_at)}</>
  }
  if (new Date(r.due_at).getTime() < now) {
    return <strong className="error">Overdue since {formatDate(r.due_at)}</strong>
  }
  return <>Due {formatDate(r.due_at)}</>
}

function ReminderForm() {
  const create = useCreateReminder()
  const applications = useApplications({ page_size: 100, sort: 'role_title' })
  const form = useForm<ReminderValues>({
    resolver: zodResolver(reminderSchema),
    defaultValues: { message: '', due_on: '', application_id: '' },
  })
  const { errors, isSubmitting } = form.formState

  const onSubmit = form.handleSubmit(async (values) => {
    await create.mutateAsync({
      message: values.message.trim(),
      due_at: fromDateInput(values.due_on)!,
      application_id: values.application_id || null,
    })
    form.reset()
  })

  return (
    <form className="company-form" onSubmit={onSubmit} noValidate>
      <label className="wide">
        What to do
        <input {...form.register('message')} />
        {errors.message && <small className="error">{errors.message.message}</small>}
      </label>
      <label>
        Due
        <input type="date" {...form.register('due_on')} />
        {errors.due_on && <small className="error">{errors.due_on.message}</small>}
      </label>
      <label>
        Application
        <select {...form.register('application_id')}>
          <option value="">None</option>
          {applications.data?.items.map((a) => (
            <option key={a.id} value={a.id}>
              {a.role_title} · {a.company.name}
            </option>
          ))}
        </select>
      </label>
      {create.isError && <p className="error wide">{create.error.message}</p>}
      <div className="actions wide">
        <button type="submit" disabled={isSubmitting}>
          Add reminder
        </button>
      </div>
    </form>
  )
}
