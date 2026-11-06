import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Schemas, unwrap } from './client'

export type Reminder = Schemas['ReminderResponse']
export type ReminderCreate = Schemas['ReminderCreate']
export type ReminderListParams = {
  due_before?: string
  include_completed?: boolean
  page?: number
  page_size?: number
}

const KEY = ['reminders'] as const

export function useReminders(params: ReminderListParams = {}) {
  return useQuery({
    queryKey: [...KEY, params],
    queryFn: () => unwrap(api.GET('/reminders', { params: { query: params } })),
    placeholderData: keepPreviousData,
  })
}

function useInvalidateReminders() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: KEY })
}

export function useCreateReminder() {
  const invalidate = useInvalidateReminders()
  return useMutation({
    mutationFn: (body: ReminderCreate) => unwrap(api.POST('/reminders', { body })),
    onSuccess: invalidate,
  })
}

export function useCompleteReminder() {
  const invalidate = useInvalidateReminders()
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.POST('/reminders/{reminder_id}/complete', {
          params: { path: { reminder_id: id } },
        }),
      ),
    onSuccess: invalidate,
  })
}

export function useDeleteReminder() {
  const invalidate = useInvalidateReminders()
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE('/reminders/{reminder_id}', { params: { path: { reminder_id: id } } })),
    onSuccess: invalidate,
  })
}
