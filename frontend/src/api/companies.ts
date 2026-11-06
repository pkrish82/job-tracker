import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Schemas, unwrap } from './client'

export type Company = Schemas['CompanyResponse']
export type CompanyCreate = Schemas['CompanyCreate']
export type CompanyUpdate = Schemas['CompanyUpdate']
export type CompanyListParams = { q?: string; page?: number; page_size?: number }

const KEY = ['companies'] as const

export function useCompanies(params: CompanyListParams = {}) {
  return useQuery({
    queryKey: [...KEY, params],
    queryFn: () => unwrap(api.GET('/companies', { params: { query: params } })),
    placeholderData: keepPreviousData,
  })
}

function useInvalidateCompanies() {
  const queryClient = useQueryClient()
  // Applications and contacts embed the company name, so refresh those too.
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: KEY }),
      queryClient.invalidateQueries({ queryKey: ['applications'] }),
      queryClient.invalidateQueries({ queryKey: ['contacts'] }),
    ])
}

export function useCreateCompany() {
  const invalidate = useInvalidateCompanies()
  return useMutation({
    mutationFn: (body: CompanyCreate) => unwrap(api.POST('/companies', { body })),
    onSuccess: invalidate,
  })
}

export function useUpdateCompany() {
  const invalidate = useInvalidateCompanies()
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: CompanyUpdate }) =>
      unwrap(api.PATCH('/companies/{company_id}', { params: { path: { company_id: id } }, body })),
    onSuccess: invalidate,
  })
}

export function useDeleteCompany() {
  const invalidate = useInvalidateCompanies()
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE('/companies/{company_id}', { params: { path: { company_id: id } } })),
    onSuccess: invalidate,
  })
}
