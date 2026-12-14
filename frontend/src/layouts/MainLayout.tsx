import { useState } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  BarChart3,
  Bell,
  CalendarRange,
  DatabaseBackup,
  FileText,
  Home,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  QrCode,
  Receipt,
  Scale,
  Settings,
  Share2,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Sparkles,
  Stethoscope,
  Sun,
  Truck,
  UserCheck,
  Users,
  X,
} from 'lucide-react'
import api from '@/services/api/client'
import { useAuth } from '@/contexts/AuthContext'
import { useLucy } from '@/contexts/LucyContext'
import { useTheme } from '@/contexts/ThemeContext'
import { LucyOrb, LucySidePanel } from '@/components/lucy/LucyComponents'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'

interface NavItem {
  label: string
  path: string
  icon: React.ComponentType<{ className?: string }>
  adminOnly?: boolean
}

const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', path: '/', icon: LayoutDashboard },
  { label: 'Lucy AI', path: '/lucy', icon: Sparkles },
  { label: 'Goat Management', path: '/goats', icon: Home },
  { label: 'Purchases', path: '/purchases', icon: ShoppingBag },
  { label: 'Cages', path: '/cages', icon: GridIcon },
  { label: 'Seasons & Batches', path: '/seasons', icon: CalendarRange },
  { label: 'Weight Management', path: '/weights', icon: Scale },
  { label: 'Vaccination & Health', path: '/health', icon: Stethoscope },
  { label: 'Expenses', path: '/expenses', icon: Receipt },
  { label: 'Sales', path: '/sales', icon: ShoppingCart },
  { label: 'Billing & Invoices', path: '/billing', icon: FileText },
  { label: 'Customers', path: '/customers', icon: UserCheck },
  { label: 'Suppliers', path: '/suppliers', icon: Truck },
  { label: 'Social Media', path: '/social-media', icon: Share2 },
  { label: 'Notifications', path: '/notifications', icon: Bell },
  { label: 'Reports', path: '/reports', icon: BarChart3 },
  { label: 'User Management', path: '/users', icon: Users, adminOnly: true },
  { label: 'Settings', path: '/settings', icon: Settings, adminOnly: true },
  { label: 'Backup & Restore', path: '/backup', icon: DatabaseBackup, adminOnly: true },
]

function GridIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className={className}>
      <rect x="3" y="3" width="7" height="7" rx="1" />
      <rect x="14" y="3" width="7" height="7" rx="1" />
      <rect x="3" y="14" width="7" height="7" rx="1" />
      <rect x="14" y="14" width="7" height="7" rx="1" />
    </svg>
  )
}

export function MainLayout() {
  const { user, logout } = useAuth()
  const { setPanelOpen } = useLucy()
  const { theme, toggleTheme } = useTheme()
  const location = useLocation()
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState<boolean>(() => {
    return localStorage.getItem('goat_crm_sidebar_collapsed') === 'true'
  })
  const [qrCodeInput, setQrCodeInput] = useState('')

  const toggleSidebarCollapse = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev
      localStorage.setItem('goat_crm_sidebar_collapsed', String(next))
      return next
    })
  }

  const { data: notifData } = useQuery({
    queryKey: ['notifications-unread'],
    queryFn: async () => (await api.get('/notifications?unread_only=true')).data,
    refetchInterval: 30000,
  })

  const unreadCount = notifData?.unread_count ?? 0

  const handleQuickScan = (e: React.FormEvent) => {
    e.preventDefault()
    const clean = qrCodeInput.trim()
    if (!clean) return
    navigate(`/goats?lookup=${encodeURIComponent(clean)}`)
    setQrCodeInput('')
  }

  const visibleNav = NAV_ITEMS.filter((item) => !item.adminOnly || user?.role === 'admin')

  return (
    <div className="min-h-screen flex bg-background text-foreground">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar (strictly fixed to viewport on both mobile and desktop) */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 h-screen bg-card border-r flex flex-col shrink-0 transition-all duration-200 lg:translate-x-0',
          sidebarCollapsed ? 'lg:w-16 w-64' : 'w-64',
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="h-16 px-3 border-b flex items-center justify-between shrink-0">
          <Link to="/" className={cn('flex items-center gap-2.5 min-w-0', sidebarCollapsed && 'lg:justify-center lg:w-full')}>
            <div className="h-9 w-9 rounded-lg bg-primary text-primary-foreground flex items-center justify-center font-bold text-lg shadow-sm shrink-0">
              GF
            </div>
            <div className={cn('min-w-0', sidebarCollapsed && 'lg:hidden')}>
              <div className="font-bold text-sm leading-tight truncate">Goat Farm CRM</div>
              <div className="text-[11px] text-muted-foreground truncate">ERP &amp; Operations</div>
            </div>
          </Link>
          <button
            className="lg:hidden p-1 rounded-md hover:bg-muted"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close side menu"
          >
            <X className="h-5 w-5" />
          </button>
          {!sidebarCollapsed && (
            <button
              className="hidden lg:inline-flex p-1.5 rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
              onClick={toggleSidebarCollapse}
              title="Collapse side menu"
              aria-label="Collapse side menu"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )}
        </div>

        <nav className="flex-1 overflow-y-auto p-2.5 space-y-1">
          {visibleNav.map((item) => {
            const Icon = item.icon
            const active =
              item.path === '/' ? location.pathname === '/' : location.pathname.startsWith(item.path)
            return (
              <Link
                key={item.path}
                to={item.path}
                title={item.label}
                onClick={() => setSidebarOpen(false)}
                className={cn(
                  'flex items-center justify-between px-3 py-2 rounded-lg text-sm font-medium transition-colors',
                  sidebarCollapsed && 'lg:justify-center lg:px-2',
                  active
                    ? 'bg-primary text-primary-foreground shadow-sm'
                    : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground'
                )}
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className={cn('truncate', sidebarCollapsed && 'lg:hidden')}>{item.label}</span>
                </span>
                {item.path === '/notifications' && unreadCount > 0 && (
                  <span
                    className={cn(
                      'px-1.5 py-0.5 text-[10px] font-bold rounded-full bg-destructive text-destructive-foreground',
                      sidebarCollapsed && 'lg:hidden'
                    )}
                  >
                    {unreadCount}
                  </span>
                )}
              </Link>
            )
          })}
        </nav>

        <div className="p-3 border-t bg-muted/30 shrink-0">
          <div className={cn('flex items-center justify-between mb-2', sidebarCollapsed && 'lg:hidden')}>
            <div className="min-w-0">
              <div className="text-xs font-semibold truncate">{user?.full_name}</div>
              <div className="text-[11px] text-muted-foreground truncate">{user?.email}</div>
            </div>
            <Badge variant={user?.role === 'admin' ? 'default' : 'secondary'} className="capitalize shrink-0">
              {user?.role}
            </Badge>
          </div>
          <Button
            variant="outline"
            size="sm"
            className="w-full"
            onClick={logout}
            title="Sign Out"
          >
            <LogOut className="h-3.5 w-3.5 shrink-0" />
            <span className={cn(sidebarCollapsed && 'lg:hidden')}>Sign Out</span>
          </Button>
        </div>
      </aside>

      {/* Main Content */}
      <div
        className={cn(
          'flex-1 flex flex-col min-w-0 transition-all duration-200',
          sidebarCollapsed ? 'lg:pl-16' : 'lg:pl-64'
        )}
      >
        <header className="h-16 border-b bg-card/80 backdrop-blur px-4 lg:px-6 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden"
              onClick={() => setSidebarOpen(true)}
              title="Open side menu"
            >
              <Menu className="h-5 w-5" />
            </Button>
            {sidebarCollapsed && (
              <Button
                variant="ghost"
                size="icon"
                className="hidden lg:inline-flex"
                onClick={toggleSidebarCollapse}
                title="Expand side menu"
              >
                <PanelLeftOpen className="h-5 w-5" />
              </Button>
            )}
            <form onSubmit={handleQuickScan} className="hidden sm:flex items-center gap-2">
              <div className="relative">
                <QrCode className="h-4 w-4 absolute left-2.5 top-2.5 text-muted-foreground" />
                <Input
                  value={qrCodeInput}
                  onChange={(e) => setQrCodeInput(e.target.value)}
                  placeholder="Lookup Goat ID / QR (e.g. SG0001)..."
                  className="pl-8 w-64 h-9"
                />
              </div>
              <Button type="submit" size="sm" variant="secondary">
                Find
              </Button>
            </form>
          </div>

          <div className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setPanelOpen(true)}
              className="gap-2 border-indigo-500/30 bg-indigo-500/5 hover:bg-indigo-500/10"
              title="Open Lucy AI Assistant"
            >
              <LucyOrb size={20} />
              <span className="hidden sm:inline text-xs font-semibold">Ask Lucy</span>
            </Button>
            <Link to="/notifications">
              <Button variant="ghost" size="icon" className="relative" title="Notifications">
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 h-4 min-w-4 px-1 rounded-full bg-destructive text-destructive-foreground text-[10px] flex items-center justify-center font-bold">
                    {unreadCount}
                  </span>
                )}
              </Button>
            </Link>
            <Button variant="ghost" size="icon" onClick={toggleTheme} title="Toggle Light/Dark Theme">
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
            {user?.role === 'admin' && (
              <Link to="/settings" className="hidden md:flex items-center gap-1 text-xs text-primary font-medium px-2 py-1 rounded-md bg-primary/10">
                <ShieldCheck className="h-3.5 w-3.5" /> Admin
              </Link>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
      <LucySidePanel />
    </div>
  )
}
