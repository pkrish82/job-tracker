import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Schemas, unwrap } from './client'

export type Application = Schemas['ApplicationResponse']
export type ApplicationCreate = Schemas['ApplicationCreate']
export type ApplicationUpdate = Schemas['ApplicationUpdate']
export type ApplicationStatus = Schemas['ApplicationStatus']
export type ApplicationSort = Schemas['ApplicationSort']
export type WorkMode = Schemas['WorkMode']
export type Source = Schemas['Source']
export type AppEvent = Schemas['EventResponse']
export type EventCreate = Schemas['EventCreate']
export type StatusChange = Schemas['StatusChangeRequest']
/** Kinds a user can add by hand; status_change only comes from a status change. */
export type ManualEventKind = Exclude<Schemas['EventKind'], 'status_change'>

export type ApplicationListParams = {
  status?: ApplicationStatus
  company_id?: string
  tag?: string
  q?: string
  archived?: boolean
  sort?: ApplicationSort
  page?: number
  page_size?: number
}

export const STATUSES = [
  'saved',
  'applied',
  'screening',
  'interviewing',
  'offer',
  'rejected',
  'withdrawn',
  'ghosted',
] as const satisfies readonly ApplicationStatus[]

export const WORK_MODES = ['onsite', 'hybrid', 'remote'] as const satisfies readonly WorkMode[]

export const SOURCES = [
  'linkedin',
  'referral',
  'recruiter',
  'direct',
  'other',
] as const satisfies readonly Source[]

export const MANUAL_EVENT_KINDS = [
  'note',
  'interview',
  'email',
  'call',
] as const satisfies readonly ManualEventKind[]

export const SORTS: { value: ApplicationSort; label: string }[] = [
  { value: '-created_at', label: 'Newest first' },
  { value: 'created_at', label: 'Oldest first' },
  { value: '-updated_at', label: 'Recently updated' },
  { value: '-applied_at', label: 'Applied (newest)' },
  { value: 'applied_at', label: 'Applied (oldest)' },
  { value: 'role_title', label: 'Role (A–Z)' },
  { value: '-role_title', label: 'Role (Z–A)' },
]

const KEY = ['applications'] as const

export function useApplications(params: ApplicationListParams) {
  return useQuery({
    queryKey: [...KEY, 'list', params],
    queryFn: () => unwrap(api.GET('/applications', { params: { query: params } })),
    placeholderData: keepPreviousData,
  })
}

export function useApplication(id: string | undefined) {
  return useQuery({
    queryKey: [...KEY, 'detail', id],
    queryFn: () =>
      unwrap(
        api.GET('/applications/{application_id}', {
          params: { path: { application_id: id! } },
        }),
      ),
    enabled: id !== undefined,
  })
}

function useInvalidateApplications() {
  const queryClient = useQueryClient()
  // Documents and reminders embed the role title, and deleting an application changes both.
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: KEY }),
      queryClient.invalidateQueries({ queryKey: ['documents'] }),
      queryClient.invalidateQueries({ queryKey: ['reminders'] }),
    ])
}

export function useCreateApplication() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: (body: ApplicationCreate) => unwrap(api.POST('/applications', { body })),
    onSuccess: invalidate,
  })
}

export function useUpdateApplication() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: ApplicationUpdate }) =>
      unwrap(
        api.PATCH('/applications/{application_id}', {
          params: { path: { application_id: id } },
          body,
        }),
      ),
    onSuccess: invalidate,
  })
}

/** The single way to change status: the API also records a status_change event. */
export function useChangeStatus() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: StatusChange }) =>
      unwrap(
        api.POST('/applications/{application_id}/status', {
          params: { path: { application_id: id } },
          body,
        }),
      ),
    onSuccess: invalidate,
  })
}

// Under the 'applications' key so any application change also refreshes timelines.
export function useEvents(id: string, page: number, pageSize = 20) {
  return useQuery({
    queryKey: [...KEY, 'events', id, page, pageSize],
    queryFn: () =>
      unwrap(
        api.GET('/applications/{application_id}/events', {
          params: { path: { application_id: id }, query: { page, page_size: pageSize } },
        }),
      ),
    placeholderData: keepPreviousData,
  })
}

export function useAddEvent() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: EventCreate }) =>
      unwrap(
        api.POST('/applications/{application_id}/events', {
          params: { path: { application_id: id } },
          body,
        }),
      ),
    onSuccess: invalidate,
  })
}

export function useDeleteApplication() {
  const invalidate = useInvalidateApplications()
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.DELETE('/applications/{application_id}', {
          params: { path: { application_id: id } },
        }),
      ),
    onSuccess: invalidate,
  })
}
