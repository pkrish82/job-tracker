import { useQuery } from '@tanstack/react-query'

// Hand-written until the client is generated from /openapi.json (build step 3).
export type HealthResponse = {
  status: string
}

async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch('/api/health', { credentials: 'include' })
  if (!response.ok) {
    throw new Error(`GET /api/health failed: ${response.status}`)
  }
  return (await response.json()) as HealthResponse
}

export function useHealth() {
  return useQuery({ queryKey: ['health'], queryFn: fetchHealth })
}
