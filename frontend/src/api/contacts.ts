import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Schemas, unwrap } from './client'

export type Contact = Schemas['ContactResponse']
export type ContactCreate = Schemas['ContactCreate']
export type ContactUpdate = Schemas['ContactUpdate']
export type ContactListParams = {
  company_id?: string
  q?: string
  page?: number
  page_size?: number
}

const KEY = ['contacts'] as const

export function useContacts(params: ContactListParams = {}) {
  return useQuery({
    queryKey: [...KEY, params],
    queryFn: () => unwrap(api.GET('/contacts', { params: { query: params } })),
    placeholderData: keepPreviousData,
  })
}

function useInvalidateContacts() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: KEY })
}

export function useCreateContact() {
  const invalidate = useInvalidateContacts()
  return useMutation({
    mutationFn: (body: ContactCreate) => unwrap(api.POST('/contacts', { body })),
    onSuccess: invalidate,
  })
}

export function useUpdateContact() {
  const invalidate = useInvalidateContacts()
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: ContactUpdate }) =>
      unwrap(api.PATCH('/contacts/{contact_id}', { params: { path: { contact_id: id } }, body })),
    onSuccess: invalidate,
  })
}

export function useDeleteContact() {
  const invalidate = useInvalidateContacts()
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE('/contacts/{contact_id}', { params: { path: { contact_id: id } } })),
    onSuccess: invalidate,
  })
}
