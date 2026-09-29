import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, apiFetch } from './client'

export type User = {
  id: string
  email: string
  created_at: string
}

export type Credentials = {
  email: string
  password: string
}

const ME_KEY = ['me'] as const

/** The signed-in user, or null when there is no valid session. */
export function useMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async (): Promise<User | null> => {
      try {
        return await apiFetch<User>('/auth/me')
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          return null
        }
        throw error
      }
    },
    retry: false,
    staleTime: Infinity,
  })
}

function useSignIn(path: '/auth/login' | '/auth/register') {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (credentials: Credentials) =>
      apiFetch<User>(path, { method: 'POST', body: JSON.stringify(credentials) }),
    onSuccess: (user) => queryClient.setQueryData(ME_KEY, user),
  })
}

export const useLogin = () => useSignIn('/auth/login')
export const useRegister = () => useSignIn('/auth/register')

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => apiFetch<void>('/auth/logout', { method: 'POST' }),
    onSettled: () => {
      // Drop everything cached for this user, then mark them signed out.
      queryClient.removeQueries()
      queryClient.setQueryData(ME_KEY, null)
    },
  })
}
