import { NavLink, Outlet, useNavigate } from 'react-router'
import { useLogout, useMe } from '../api/auth'

export function Layout() {
  const me = useMe()
  const logout = useLogout()
  const navigate = useNavigate()

  const onLogout = () => logout.mutate(undefined, { onSettled: () => navigate('/login') })

  return (
    <>
      <header className="topbar">
        <nav>
          <strong>JobTrack</strong>
          <NavLink to="/" end>
            Applications
          </NavLink>
          <NavLink to="/board">Board</NavLink>
          <NavLink to="/companies">Companies</NavLink>
          <NavLink to="/contacts">Contacts</NavLink>
          <NavLink to="/tags">Tags</NavLink>
          <NavLink to="/documents">Documents</NavLink>
          <NavLink to="/reminders">Reminders</NavLink>
          <NavLink to="/stats">Stats</NavLink>
        </nav>
        <span>
          {me.data?.email}{' '}
          <button type="button" onClick={onLogout} disabled={logout.isPending}>
            Sign out
          </button>
        </span>
      </header>
      <main>
        <Outlet />
      </main>
    </>
  )
}
