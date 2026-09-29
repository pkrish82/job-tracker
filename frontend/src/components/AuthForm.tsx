import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, Navigate, useLocation, useNavigate } from 'react-router'
import { z } from 'zod'
import { type Credentials, useLogin, useMe, useRegister } from '../api/auth'

const loginSchema = z.object({
  email: z.email('Enter a valid email'),
  password: z.string().min(1, 'Enter your password'),
})

const registerSchema = z.object({
  email: z.email('Enter a valid email'),
  password: z
    .string()
    .min(8, 'Use at least 8 characters')
    .max(128, 'Use at most 128 characters'),
})

type Mode = 'login' | 'register'

export function AuthForm({ mode }: { mode: Mode }) {
  const me = useMe()
  const login = useLogin()
  const register = useRegister()
  const mutation = mode === 'login' ? login : register
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/'

  const form = useForm<Credentials>({
    resolver: zodResolver(mode === 'login' ? loginSchema : registerSchema),
  })
  const { errors, isSubmitting } = form.formState

  if (me.data) {
    return <Navigate to={from} replace />
  }

  const onSubmit = form.handleSubmit(async (values) => {
    await mutation.mutateAsync(values)
    navigate(from, { replace: true })
  })

  const title = mode === 'login' ? 'Sign in' : 'Create an account'

  return (
    <form className="auth-form" onSubmit={onSubmit} noValidate>
      <h1>{title}</h1>

      <label>
        Email
        <input type="email" autoComplete="email" {...form.register('email')} />
      </label>
      {errors.email && <p className="error">{errors.email.message}</p>}

      <label>
        Password
        <input
          type="password"
          autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          {...form.register('password')}
        />
      </label>
      {errors.password && <p className="error">{errors.password.message}</p>}

      {mutation.isError && <p className="error">{mutation.error.message}</p>}

      <button type="submit" disabled={isSubmitting}>
        {title}
      </button>

      {mode === 'login' ? (
        <p>
          No account? <Link to="/register">Create one</Link>
        </p>
      ) : (
        <p>
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      )}
    </form>
  )
}
