import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Schemas, unwrap } from './client'

export type AppDocument = Schemas['DocumentResponse']
export type DocumentKind = Schemas['DocumentKind']
export type DocumentListParams = {
  application_id?: string
  kind?: DocumentKind
  page?: number
  page_size?: number
}

export const DOCUMENT_KINDS: { value: DocumentKind; label: string }[] = [
  { value: 'resume', label: 'Résumé' },
  { value: 'cover_letter', label: 'Cover letter' },
  { value: 'portfolio', label: 'Portfolio' },
]

export const kindLabel = (kind: DocumentKind) =>
  DOCUMENT_KINDS.find((k) => k.value === kind)?.label ?? kind

// Same limits as the API; checked here so a bad file fails before it uploads.
export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024
export const ACCEPTED_FILES = '.pdf,.doc,.docx,.odt,.rtf,.txt,.md,.png,.jpg,.jpeg'

/** A plain link works: the session cookie goes with it and the API sends an attachment. */
export const downloadUrl = (id: string) => `/api/documents/${id}/download`

const KEY = ['documents'] as const

export function useDocuments(params: DocumentListParams = {}) {
  return useQuery({
    queryKey: [...KEY, params],
    queryFn: () => unwrap(api.GET('/documents', { params: { query: params } })),
    placeholderData: keepPreviousData,
  })
}

type Upload = { file: File; kind: DocumentKind; applicationId?: string | null }

export function useUploadDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ file, kind, applicationId }: Upload) => {
      const form = new FormData()
      form.append('file', file)
      form.append('kind', kind)
      if (applicationId) {
        form.append('application_id', applicationId)
      }
      return unwrap(
        api.POST('/documents', {
          // The generated type describes the fields; the serializer sends the real FormData.
          body: { file: '', kind },
          bodySerializer: () => form,
        }),
      )
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  })
}

export function useDeleteDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE('/documents/{document_id}', { params: { path: { document_id: id } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  })
}
