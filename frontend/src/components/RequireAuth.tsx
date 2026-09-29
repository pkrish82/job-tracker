import { Navigate, Outlet, useLocation } from 'react-router'
import { useMe } from '../api/auth'

/** Renders child routes only for a signed-in user; otherwise redirects to /login. */
export function RequireAuth() {
  const me = useMe()
  const location = useLocation()

  if (me.isPending) {
    return <p>Loading…</p>
  }
  if (me.isError) {
    return <p className="error">Could not reach the API: {me.error.message}</p>
  }
  if (!me.data) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <Outlet />
}
