import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api, type Schemas, unwrap } from './client'

export type Stats = Schemas['StatsResponse']
export type StatusCount = Schemas['StatusCount']

export function useStats() {
  return useQuery({
    // Under 'applications' so any application or status change refreshes the dashboard.
    queryKey: ['applications', 'stats'],
    queryFn: () => unwrap(api.GET('/stats')),
    placeholderData: keepPreviousData,
  })
}
