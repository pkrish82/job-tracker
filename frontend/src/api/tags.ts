import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Schemas, unwrap } from './client'

export type Tag = Schemas['TagResponse']

const KEY = ['tags'] as const

export function useTags() {
  return useQuery({
    queryKey: KEY,
    queryFn: () => unwrap(api.GET('/tags', { params: { query: { page_size: 100 } } })),
  })
}

export function useCreateTag() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (name: string) => unwrap(api.POST('/tags', { body: { name } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: KEY }),
  })
}

export function useDeleteTag() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE('/tags/{tag_id}', { params: { path: { tag_id: id } } })),
    // Application responses embed their tags, so refresh those too.
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: KEY }),
        queryClient.invalidateQueries({ queryKey: ['applications'] }),
      ]),
  })
}
