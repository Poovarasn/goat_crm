import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { SelectField } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import type { Season } from '@/types'

export function ReportsPage() {
  const [seasonId, setSeasonId] = useState('')
  const [activeTab, setActiveTab] = useState<'financial' | 'purchase' | 'medical' | 'weight' | 'sales'>('financial')

  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })
  const { data, isLoading } = useQuery({
    queryKey: ['reports-overview', seasonId],
    queryFn: async () => (await api.get(`/reports/overview${seasonId ? `?season_id=${seasonId}` : ''}`)).data,
  })

  const exportFile = async (fmt: 'xlsx' | 'csv' | 'pdf') => {
    const p = new URLSearchParams({ report_type: activeTab, file_format: fmt })
    if (seasonId) p.set('season_id', seasonId)
    const res = await api.get(`/reports/export?${p.toString()}`, { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `${activeTab}_report.${fmt}`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Business Reports &amp; Analytics</h1>
          <p className="text-sm text-muted-foreground">Accurate farm accounting with Excel, CSV, and PDF exports</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <SelectField value={seasonId} onChange={(e) => setSeasonId(e.target.value)} className="w-48">
            <option value="">All Seasons</option>
            {seasons.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </SelectField>
          <Button variant="outline" size="sm" onClick={() => exportFile('xlsx')}>
            <Download className="h-4 w-4" /> Excel
          </Button>
          <Button variant="outline" size="sm" onClick={() => exportFile('csv')}>
            <Download className="h-4 w-4" /> CSV
          </Button>
          <Button size="sm" onClick={() => exportFile('pdf')}>
            <Download className="h-4 w-4" /> PDF
          </Button>
        </div>
      </div>

      {isLoading || !data ? (
        <div className="p-8 text-center text-muted-foreground">Calculating reports...</div>
      ) : (
        <Tabs value={activeTab} onValueChange={(v: any) => setActiveTab(v)}>
          <TabsList className="flex-wrap h-auto">
            <TabsTrigger value="financial">Financial &amp; P&amp;L</TabsTrigger>
            <TabsTrigger value="purchase">Purchases</TabsTrigger>
            <TabsTrigger value="medical">Medical &amp; Vaccines</TabsTrigger>
            <TabsTrigger value="weight">Weight &amp; Readiness</TabsTrigger>
            <TabsTrigger value="sales">Sales &amp; Customers</TabsTrigger>
          </TabsList>

          <TabsContent value="financial" className="space-y-4">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <Card>
                <CardContent className="p-4">
                  <div className="text-xs text-muted-foreground">Purchase Investment</div>
                  <div className="text-lg font-bold">{formatINR(data.financial_report.total_purchase_investment)}</div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <div className="text-xs text-muted-foreground">Operational Expenses</div>
                  <div className="text-lg font-bold">{formatINR(data.financial_report.total_operational_expenses)}</div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <div className="text-xs text-muted-foreground">Sales Revenue</div>
                  <div className="text-lg font-bold text-emerald-600">{formatINR(data.financial_report.total_sales_revenue)}</div>
                </CardContent>
              </Card>
              <Card>
                <CardContent className="p-4">
                  <div className="text-xs text-muted-foreground">Net Profit / (Loss)</div>
                  <div className={`text-lg font-bold ${data.financial_report.net_profit >= 0 ? 'text-emerald-600' : 'text-destructive'}`}>
                    {formatINR(data.financial_report.net_profit)}
                  </div>
                </CardContent>
              </Card>
            </div>
            <Card>
              <CardHeader>
                <CardTitle>Profit per Season</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Season</TableHead>
                      <TableHead>Purchases</TableHead>
                      <TableHead>Op. Expenses</TableHead>
                      <TableHead>Sales Revenue</TableHead>
                      <TableHead>Net P&amp;L</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.financial_report.profit_per_season.map((row: any) => (
                      <TableRow key={row.season}>
                        <TableCell className="font-medium">{row.season}</TableCell>
                        <TableCell>{formatINR(row.purchase_investment)}</TableCell>
                        <TableCell>{formatINR(row.operational_expenses)}</TableCell>
                        <TableCell>{formatINR(row.sales_revenue)}</TableCell>
                        <TableCell className={row.net_profit >= 0 ? 'text-emerald-600 font-semibold' : 'text-destructive font-semibold'}>
                          {formatINR(row.net_profit)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="purchase">
            <Card>
              <CardHeader>
                <CardTitle>Supplier-wise Purchases ({data.purchase_report.total_goats_purchased} goats)</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Supplier</TableHead>
                      <TableHead>Orders</TableHead>
                      <TableHead>Goats</TableHead>
                      <TableHead>Total Amount</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.purchase_report.by_supplier.map((r: any) => (
                      <TableRow key={r.supplier}>
                        <TableCell className="font-medium">{r.supplier}</TableCell>
                        <TableCell>{r.purchases}</TableCell>
                        <TableCell>{r.goats}</TableCell>
                        <TableCell>{formatINR(r.total_amount)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="medical">
            <Card>
              <CardHeader>
                <CardTitle>
                  Medical Summary &bull; Pending: {data.medical_report.pending_vaccinations} &bull; Overdue:{' '}
                  {data.medical_report.overdue_treatments}
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Goat ID</TableHead>
                      <TableHead>Total Medical Spend</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.medical_report.goat_wise_expenses.map((r: any) => (
                      <TableRow key={r.goat_code}>
                        <TableCell className="font-medium">{r.goat_code}</TableCell>
                        <TableCell>{formatINR(r.medical_expense)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="weight">
            <Card>
              <CardHeader>
                <CardTitle>
                  Ready for Sale: {data.weight_report.ready_for_sale_count} &bull; Below Target: {data.weight_report.below_target_count}
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Cage</TableHead>
                      <TableHead>Name</TableHead>
                      <TableHead>Goats</TableHead>
                      <TableHead>Avg Weight (kg)</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.weight_report.cage_wise_average_weight.map((r: any) => (
                      <TableRow key={r.cage_number}>
                        <TableCell className="font-medium">{r.cage_number}</TableCell>
                        <TableCell>{r.name}</TableCell>
                        <TableCell>{r.goat_count}</TableCell>
                        <TableCell>{r.avg_weight_kg} kg</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="sales">
            <Card>
              <CardHeader>
                <CardTitle>Customer-wise Sales ({formatINR(data.sales_report.total_sales_revenue)})</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Customer</TableHead>
                      <TableHead>Orders</TableHead>
                      <TableHead>Goats</TableHead>
                      <TableHead>Revenue</TableHead>
                      <TableHead>Pending</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.sales_report.by_customer.map((r: any) => (
                      <TableRow key={r.customer}>
                        <TableCell className="font-medium">{r.customer}</TableCell>
                        <TableCell>{r.orders}</TableCell>
                        <TableCell>{r.goats}</TableCell>
                        <TableCell>{formatINR(r.revenue)}</TableCell>
                        <TableCell>{formatINR(r.pending)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      )}
    </div>
  )
}
