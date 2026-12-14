import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Download, Filter, RefreshCw } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { LucyDashboardSection } from '@/components/lucy/LucyComponents'
import { Button } from '@/components/ui/button'
import { Input, Label, SelectField } from '@/components/ui/input'
import type { Season } from '@/types'

const PIE_COLORS = ['#15803d', '#eab308', '#dc2626']

export function DashboardPage() {
  const [seasonId, setSeasonId] = useState<string>('')
  const [startDate, setStartDate] = useState<string>('')
  const [endDate, setEndDate] = useState<string>('')

  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['dashboard', seasonId, startDate, endDate],
    queryFn: async () => {
      const params = new URLSearchParams()
      if (seasonId) params.set('season_id', seasonId)
      if (startDate) params.set('start_date', startDate)
      if (endDate) params.set('end_date', endDate)
      return (await api.get(`/dashboard?${params.toString()}`)).data
    },
  })

  const handleExport = async (fmt: 'xlsx' | 'pdf') => {
    const params = new URLSearchParams({ report_type: 'financial', file_format: fmt })
    if (seasonId) params.set('season_id', seasonId)
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    const res = await api.get(`/reports/export?${params.toString()}`, { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `farm_dashboard_financial.${fmt}`
    a.click()
    URL.revokeObjectURL(url)
  }

  const gs = data?.goat_stats
  const fs = data?.financial_stats
  const charts = data?.charts

  const goatCards = gs
    ? [
        { label: 'Total Purchased', value: gs.total_purchased },
        { label: 'Current Live Animals', value: `${gs.current_live_count} (${gs.goat_species_count ?? 0}G / ${gs.sheep_species_count ?? 0}S)`, highlight: true },
        { label: 'Animals Sold', value: gs.sold_count },
        { label: 'Deceased', value: gs.deceased_count },
        { label: 'Under Treatment', value: gs.under_treatment_count },
        { label: 'Males (For Sale)', value: gs.male_count },
        { label: 'Breeding Females (Not for Sale)', value: `${gs.breeding_females_count ?? gs.female_count} (${gs.pregnant_females_count ?? 0} Pregnant)` },
        { label: 'Kids / Lambs', value: gs.kids_count },
        { label: 'Mature', value: gs.mature_count },
        { label: 'Ready for Sale', value: gs.ready_for_sale_count, highlight: true },
      ]
    : []

  const finCards = fs
    ? [
        { label: 'Purchase Investment', value: formatINR(fs.total_purchase_investment) },
        { label: 'Vaccination Expenses', value: formatINR(fs.total_vaccination_expenses) },
        { label: 'Medical Expenses (All)', value: formatINR(fs.total_medical_expenses) },
        { label: 'Feed Expenses', value: formatINR(fs.total_feed_expenses) },
        { label: 'Other Farm Expenses', value: formatINR(fs.other_farm_expenses) },
        { label: 'Total Sales Revenue', value: formatINR(fs.total_sales_revenue), positive: true },
        { label: 'Outstanding Customer Dues', value: formatINR(fs.total_outstanding_customer_payments) },
        { label: 'Pending Supplier Dues', value: formatINR(fs.total_supplier_payments_pending) },
        { label: 'Total Profit', value: formatINR(fs.total_profit), positive: true },
        { label: 'Total Loss', value: formatINR(fs.total_loss), negative: fs.total_loss > 0 },
        { label: 'Avg Purchase / Goat', value: formatINR(fs.avg_purchase_price_per_goat) },
        { label: 'Avg Selling / Goat', value: formatINR(fs.avg_selling_price_per_goat) },
      ]
    : []

  return (
    <div className="space-y-6">
      {/* Header & Filters */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Farm Operations Dashboard</h1>
          <p className="text-sm text-muted-foreground">Live flock analytics, growth tracking, and financial P&amp;L</p>
        </div>

        <div className="flex flex-wrap items-end gap-2">
          <div>
            <Label>Season</Label>
            <SelectField value={seasonId} onChange={(e) => setSeasonId(e.target.value)} className="w-44">
              <option value="">All Seasons</option>
              {seasons.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </SelectField>
          </div>
          <div>
            <Label>From</Label>
            <Input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="w-36" />
          </div>
          <div>
            <Label>To</Label>
            <Input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="w-36" />
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setSeasonId('')
              setStartDate('')
              setEndDate('')
            }}
          >
            <Filter className="h-3.5 w-3.5" /> Reset
          </Button>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
          <Button variant="outline" size="sm" onClick={() => handleExport('xlsx')}>
            <Download className="h-3.5 w-3.5" /> Excel
          </Button>
          <Button size="sm" onClick={() => handleExport('pdf')}>
            <Download className="h-3.5 w-3.5" /> PDF
          </Button>
        </div>
      </div>

      {isLoading ? (
        <div className="p-8 text-center text-muted-foreground">Loading farm analytics...</div>
      ) : (
        <>
          {/* Lucy AI Intelligence Section */}
          <LucyDashboardSection />

          {/* Goat Statistics */}
          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">Goat Statistics</h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
              {goatCards.map((c) => (
                <Card key={c.label} className={c.highlight ? 'border-primary/40 bg-primary/5' : ''}>
                  <CardContent className="p-4">
                    <div className="text-xs text-muted-foreground">{c.label}</div>
                    <div className="text-2xl font-bold mt-1">{c.value}</div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>

          {/* Financial Statistics */}
          <section className="space-y-3">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
              Financial Statistics (INR)
            </h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3">
              {finCards.map((c) => (
                <Card key={c.label}>
                  <CardContent className="p-4">
                    <div className="text-xs text-muted-foreground">{c.label}</div>
                    <div
                      className={`text-lg font-bold mt-1 ${
                        c.positive
                          ? 'text-emerald-600 dark:text-emerald-400'
                          : c.negative
                            ? 'text-destructive'
                            : ''
                      }`}
                    >
                      {c.value}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>

          {/* Season & Cage distribution */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle>Total Goats by Season</CardTitle>
              </CardHeader>
              <CardContent className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={gs?.by_season || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="name" fontSize={12} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#15803d" radius={[4, 4, 0, 0]} name="Live Goats" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Total Goats by Cage</CardTitle>
              </CardHeader>
              <CardContent className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={gs?.by_cage || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="name" fontSize={11} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0d9488" radius={[4, 4, 0, 0]} name="Goats" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>

          {/* 8 Visual Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle>Goat Population Growth</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={charts?.population_growth || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="month" fontSize={12} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Area type="monotone" dataKey="population" stroke="#15803d" fill="#15803d" fillOpacity={0.2} />
                  </AreaChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Weight Growth Trend (Avg kg)</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={charts?.weight_growth || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="date" fontSize={11} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Line type="monotone" dataKey="avg_weight_kg" stroke="#0284c7" strokeWidth={2.5} name="Avg Weight (kg)" />
                  </LineChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Goat Purchases by Month</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts?.purchases_by_month || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="month" fontSize={12} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="goats" fill="#ca8a04" name="Goats Purchased" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Goat Sales by Month</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts?.sales_by_month || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="month" fontSize={12} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="goats" fill="#16a34a" name="Goats Sold" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Monthly Expenses vs Revenue</CardTitle>
              </CardHeader>
              <CardContent className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={charts?.monthly_financials || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="month" fontSize={12} />
                    <YAxis fontSize={12} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="expenses" fill="#ef4444" name="Op. Expenses" />
                    <Bar dataKey="revenue" fill="#16a34a" name="Revenue" />
                  </BarChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>
                  Monthly Profit &amp; Loss &bull; Vaccination Completion:{' '}
                  {charts?.vaccination_completion?.completion_pct ?? 0}%
                </CardTitle>
              </CardHeader>
              <CardContent className="h-64 grid grid-cols-1 sm:grid-cols-2 gap-2">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={charts?.monthly_financials || []}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                    <XAxis dataKey="month" fontSize={11} />
                    <YAxis fontSize={11} />
                    <Tooltip />
                    <Line type="monotone" dataKey="profit_loss" stroke="#7c3aed" strokeWidth={2} name="Monthly P&L" />
                  </LineChart>
                </ResponsiveContainer>
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={charts?.vaccination_completion?.breakdown || []}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={38}
                      outerRadius={65}
                      label
                    >
                      {(charts?.vaccination_completion?.breakdown || []).map((_: any, i: number) => (
                        <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
