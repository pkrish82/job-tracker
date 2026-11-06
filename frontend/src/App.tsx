import { Navigate, Route, Routes } from 'react-router'
import { AuthForm } from './components/AuthForm'
import { Layout } from './components/Layout'
import { RequireAuth } from './components/RequireAuth'
import { ApplicationDetailPage } from './routes/ApplicationDetailPage'
import { ApplicationFormPage } from './routes/ApplicationFormPage'
import { ApplicationsPage } from './routes/ApplicationsPage'
import { BoardPage } from './routes/BoardPage'
import { CompaniesPage } from './routes/CompaniesPage'
import { ContactsPage } from './routes/ContactsPage'
import { DocumentsPage } from './routes/DocumentsPage'
import { RemindersPage } from './routes/RemindersPage'
import { StatsPage } from './routes/StatsPage'
import { TagsPage } from './routes/TagsPage'

function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthForm key="login" mode="login" />} />
      <Route path="/register" element={<AuthForm key="register" mode="register" />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route path="/" element={<ApplicationsPage />} />
          <Route path="/board" element={<BoardPage />} />
          <Route path="/applications/new" element={<ApplicationFormPage />} />
          <Route path="/applications/:id" element={<ApplicationDetailPage />} />
          <Route path="/applications/:id/edit" element={<ApplicationFormPage />} />
          <Route path="/companies" element={<CompaniesPage />} />
          <Route path="/contacts" element={<ContactsPage />} />
          <Route path="/tags" element={<TagsPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/reminders" element={<RemindersPage />} />
          <Route path="/stats" element={<StatsPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
