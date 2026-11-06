import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'
import { useApplications } from '../api/applications'
import {
  ACCEPTED_FILES,
  type AppDocument,
  DOCUMENT_KINDS,
  downloadUrl,
  kindLabel,
  MAX_UPLOAD_BYTES,
  useDeleteDocument,
  useUploadDocument,
} from '../api/documents'
import { formatDate } from '../format'

const uploadSchema = z.object({
  files: z
    .custom<FileList>((v) => v instanceof FileList && v.length === 1, 'Choose a file')
    .refine((files) => files[0]?.size <= MAX_UPLOAD_BYTES, 'File is larger than the 10 MB limit'),
  kind: z.enum(['resume', 'cover_letter', 'portfolio']),
  application_id: z.string(),
})

type UploadValues = z.infer<typeof uploadSchema>

/** With `applicationId`, uploads attach there. Without it, the user can pick an application. */
export function DocumentUploadForm({ applicationId }: { applicationId?: string }) {
  const upload = useUploadDocument()
  const applications = useApplications({ page_size: 100, sort: 'role_title' })
  const form = useForm<UploadValues>({
    resolver: zodResolver(uploadSchema),
    defaultValues: { kind: 'resume', application_id: '' },
  })
  const { errors, isSubmitting } = form.formState

  const onSubmit = form.handleSubmit(async (values) => {
    await upload.mutateAsync({
      file: values.files[0],
      kind: values.kind,
      applicationId: applicationId ?? values.application_id,
    })
    form.reset()
  })

  return (
    <form className="company-form" onSubmit={onSubmit} noValidate>
      <label>
        File
        <input type="file" accept={ACCEPTED_FILES} {...form.register('files')} />
        <small className="muted">PDF, Word, text, or image, up to 10 MB</small>
        {errors.files && <small className="error">{errors.files.message}</small>}
      </label>
      <label>
        Type
        <select {...form.register('kind')}>
          {DOCUMENT_KINDS.map((k) => (
            <option key={k.value} value={k.value}>
              {k.label}
            </option>
          ))}
        </select>
      </label>
      {!applicationId && (
        <label>
          Application
          <select {...form.register('application_id')}>
            <option value="">None (library)</option>
            {applications.data?.items.map((a) => (
              <option key={a.id} value={a.id}>
                {a.role_title} · {a.company.name}
              </option>
            ))}
          </select>
        </label>
      )}
      {upload.isError && <p className="error wide">{upload.error.message}</p>}
      <div className="actions wide">
        <button type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'Uploading…' : 'Upload'}
        </button>
      </div>
    </form>
  )
}

export function DocumentList({
  documents,
  showApplication = false,
}: {
  documents: AppDocument[]
  showApplication?: boolean
}) {
  const remove = useDeleteDocument()

  const onDelete = (document: AppDocument) => {
    if (window.confirm(`Delete “${document.filename}”? This cannot be undone.`)) {
      remove.mutate(document.id)
    }
  }

  return (
    <>
      {remove.isError && <p className="error">{remove.error.message}</p>}
      <ul className="company-list">
        {documents.map((d) => (
          <li key={d.id}>
            <div>
              <a href={downloadUrl(d.id)}>{d.filename}</a>
              <div className="muted">
                {kindLabel(d.kind)} · {formatDate(d.created_at)}
                {showApplication && (
                  <>
                    {' · '}
                    {d.application ? (
                      <Link to={`/applications/${d.application.id}`}>
                        {d.application.role_title}
                      </Link>
                    ) : (
                      'Library'
                    )}
                  </>
                )}
              </div>
            </div>
            <button
              type="button"
              className="danger"
              onClick={() => onDelete(d)}
              disabled={remove.isPending}
            >
              Delete
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}
