import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError, api, type Schemas, unwrap } from './client'

export type User = Schemas['UserResponse']
export type Credentials = Schemas['LoginRequest']

const ME_KEY = ['me'] as const

/** The signed-in user, or null when there is no valid session. */
export function useMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async (): Promise<User | null> => {
      try {
        return await unwrap(api.GET('/auth/me'))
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
    mutationFn: (credentials: Credentials) => unwrap(api.POST(path, { body: credentials })),
    onSuccess: (user) => queryClient.setQueryData(ME_KEY, user),
  })
}

export const useLogin = () => useSignIn('/auth/login')
export const useRegister = () => useSignIn('/auth/register')

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => unwrap(api.POST('/auth/logout')),
    onSettled: () => {
      // Drop everything cached for this user, then mark them signed out.
      queryClient.removeQueries()
      queryClient.setQueryData(ME_KEY, null)
    },
  })
}
