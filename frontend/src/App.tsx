import { Navigate, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from '@/contexts/AuthContext'
import { LucyProvider } from '@/contexts/LucyContext'
import { ThemeProvider } from '@/contexts/ThemeContext'
import { MainLayout } from '@/layouts/MainLayout'
import { LoginPage } from '@/pages/LoginPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { LucyPage } from '@/pages/LucyPage'
import { GoatsPage } from '@/pages/GoatsPage'
import { PurchasesPage } from '@/pages/PurchasesPage'
import { CagesPage } from '@/pages/CagesPage'
import { SeasonsPage } from '@/pages/SeasonsPage'
import { WeightsPage } from '@/pages/WeightsPage'
import { HealthPage } from '@/pages/HealthPage'
import { ExpensesPage } from '@/pages/ExpensesPage'
import { SalesPage } from '@/pages/SalesPage'
import { BillingPage } from '@/pages/BillingPage'
import { CustomersPage } from '@/pages/CustomersPage'
import { SuppliersPage } from '@/pages/SuppliersPage'
import { SocialMediaPage } from '@/pages/SocialMediaPage'
import { NotificationsPage } from '@/pages/NotificationsPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { UsersPage } from '@/pages/UsersPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { BackupPage } from '@/pages/BackupPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 10_000,
    },
  },
})

function ProtectedRoute({ children, adminOnly = false }: { children: React.ReactNode; adminOnly?: boolean }) {
  const { user, loading } = useAuth()
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-muted-foreground">Loading session...</div>
  }
  if (!user) {
    return <Navigate to="/login" replace />
  }
  if (adminOnly && user.role !== 'admin') {
    return <Navigate to="/" replace />
  }
  return <>{children}</>
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <LucyProvider>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                element={
                  <ProtectedRoute>
                    <MainLayout />
                  </ProtectedRoute>
                }
              >
                <Route path="/" element={<DashboardPage />} />
                <Route path="/lucy" element={<LucyPage />} />
              <Route path="/goats" element={<GoatsPage />} />
              <Route path="/purchases" element={<PurchasesPage />} />
              <Route path="/cages" element={<CagesPage />} />
              <Route path="/seasons" element={<SeasonsPage />} />
              <Route path="/weights" element={<WeightsPage />} />
              <Route path="/health" element={<HealthPage />} />
              <Route path="/expenses" element={<ExpensesPage />} />
              <Route path="/sales" element={<SalesPage />} />
              <Route path="/billing" element={<BillingPage />} />
              <Route path="/customers" element={<CustomersPage />} />
              <Route path="/suppliers" element={<SuppliersPage />} />
              <Route path="/social-media" element={<SocialMediaPage />} />
              <Route path="/notifications" element={<NotificationsPage />} />
              <Route path="/reports" element={<ReportsPage />} />
              <Route
                path="/users"
                element={
                  <ProtectedRoute adminOnly>
                    <UsersPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/settings"
                element={
                  <ProtectedRoute adminOnly>
                    <SettingsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/backup"
                element={
                  <ProtectedRoute adminOnly>
                    <BackupPage />
                  </ProtectedRoute>
                }
              />
            </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </LucyProvider>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  )
}
