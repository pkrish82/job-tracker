import { useState } from 'react'
import { DOCUMENT_KINDS, type DocumentKind, useDocuments } from '../api/documents'
import { DocumentList, DocumentUploadForm } from '../components/Documents'
import { Pagination } from '../components/Pagination'

const PAGE_SIZE = 20

export function DocumentsPage() {
  const [page, setPage] = useState(1)
  const [kind, setKind] = useState<DocumentKind | ''>('')
  const documents = useDocuments({ kind: kind || undefined, page, page_size: PAGE_SIZE })

  return (
    <>
      <h1>Documents</h1>

      <DocumentUploadForm />

      <div className="filters">
        <select
          aria-label="Type"
          value={kind}
          onChange={(e) => {
            setKind(e.target.value as DocumentKind | '')
            setPage(1)
          }}
        >
          <option value="">Any type</option>
          {DOCUMENT_KINDS.map((k) => (
            <option key={k.value} value={k.value}>
              {k.label}
            </option>
          ))}
        </select>
      </div>

      {documents.isPending && <p>Loading…</p>}
      {documents.isError && <p className="error">{documents.error.message}</p>}
      {documents.data?.total === 0 && (
        <p className="muted">{kind ? 'No documents of this type.' : 'No documents yet.'}</p>
      )}
      {documents.data && documents.data.total > 0 && (
        <>
          <DocumentList documents={documents.data.items} showApplication />
          <Pagination
            page={documents.data.page}
            pageSize={documents.data.page_size}
            total={documents.data.total}
            onPage={setPage}
          />
        </>
      )}
    </>
  )
}
