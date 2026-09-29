import { Navigate, Route, Routes } from 'react-router'
import { AuthForm } from './components/AuthForm'
import { RequireAuth } from './components/RequireAuth'
import { HomePage } from './routes/HomePage'

function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthForm key="login" mode="login" />} />
      <Route path="/register" element={<AuthForm key="register" mode="register" />} />
      <Route element={<RequireAuth />}>
        <Route path="/" element={<HomePage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
