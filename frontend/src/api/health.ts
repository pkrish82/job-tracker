import { useQuery } from '@tanstack/react-query'
import { apiFetch } from './client'

export type HealthResponse = {
  status: string
}

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => apiFetch<HealthResponse>('/health'),
  })
}
