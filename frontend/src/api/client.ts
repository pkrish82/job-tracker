import createClient from 'openapi-fetch'
import type { components, paths } from './schema'

// schema.d.ts is generated: run `npm run gen:api` with the backend running.
export type Schemas = components['schemas']

export const api = createClient<paths>({ baseUrl: '/api', credentials: 'include' })

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type Result<T> = { data?: T; error?: unknown; response: Response }

/** Resolves to the response data, or throws ApiError with the API's message. */
export async function unwrap<T>(request: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await request
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(error, response.status))
  }
  return data as T
}

function errorMessage(error: unknown, status: number): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail
  if (typeof detail === 'string') {
    return detail
  }
  // FastAPI validation errors: [{ loc, msg, ... }]
  if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') {
    return detail[0].msg as string
  }
  return `Request failed (${status})`
}
