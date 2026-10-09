import { Navigate, Route, Routes } from 'react-router'
import { AuthForm } from './components/AuthForm'
import { Layout } from './components/Layout'
import { RequireAuth } from './components/RequireAuth'
import { ApplicationFormPage } from './routes/ApplicationFormPage'
import { ApplicationsPage } from './routes/ApplicationsPage'
import { CompaniesPage } from './routes/CompaniesPage'

function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthForm key="login" mode="login" />} />
      <Route path="/register" element={<AuthForm key="register" mode="register" />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route path="/" element={<ApplicationsPage />} />
          <Route path="/applications/new" element={<ApplicationFormPage />} />
          <Route path="/applications/:id" element={<ApplicationFormPage />} />
          <Route path="/companies" element={<CompaniesPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
