import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileDown, Plus, Trash2 } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Cage, Season } from '@/types'

export function ExpensesPage() {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [catFilter, setCatFilter] = useState('')
  const [seasonFilter, setSeasonFilter] = useState('')
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [form, setForm] = useState({
    expense_date: new Date().toISOString().slice(0, 10),
    category: 'Feed expenses',
    description: '',
    amount: '',
    payment_method: 'UPI',
    recipient_name: '',
    season_id: '',
    cage_id: '',
    notes: '',
  })

  const { data: categories = [] } = useQuery<string[]>({
    queryKey: ['expense-categories'],
    queryFn: async () => (await api.get('/expenses/categories')).data,
  })
  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })
  const { data: cages = [] } = useQuery<Cage[]>({
    queryKey: ['cages'],
    queryFn: async () => (await api.get('/cages')).data,
  })

  const { data: expensesData } = useQuery({
    queryKey: ['expenses', catFilter, seasonFilter],
    queryFn: async () => {
      const p = new URLSearchParams({ page_size: '100' })
      if (catFilter) p.set('category', catFilter)
      if (seasonFilter) p.set('season_id', seasonFilter)
      return (await api.get(`/expenses?${p.toString()}`)).data
    },
  })
  const { data: summary } = useQuery({
    queryKey: ['expenses-summary', seasonFilter],
    queryFn: async () => {
      const p = seasonFilter ? `?season_id=${seasonFilter}` : ''
      return (await api.get(`/expenses/summary${p}`)).data
    },
  })

  const createMut = useMutation({
    mutationFn: async () =>
      (
        await api.post('/expenses', {
          expense_date: form.expense_date,
          category: form.category,
          description: form.description,
          amount: Number(form.amount),
          payment_method: form.payment_method,
          recipient_name: form.recipient_name || null,
          season_id: form.season_id ? Number(form.season_id) : null,
          cage_id: form.cage_id ? Number(form.cage_id) : null,
          notes: form.notes || null,
        })
      ).data,
    onSuccess: () => {
      setOpen(false)
      setErrorMsg(null)
      qc.invalidateQueries({ queryKey: ['expenses'] })
      qc.invalidateQueries({ queryKey: ['expenses-summary'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to add expense.'),
  })

  const deleteExp = async (id: number) => {
    try {
      await api.delete(`/expenses/${id}`)
      qc.invalidateQueries({ queryKey: ['expenses'] })
      qc.invalidateQueries({ queryKey: ['expenses-summary'] })
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Cannot delete linked expense.')
    }
  }

  const downloadReceipt = async (id: number, code: string) => {
    const res = await api.get(`/expenses/${id}/receipt-pdf`, { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `${code}_receipt.pdf`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Expense Management</h1>
          <p className="text-sm text-muted-foreground">
            Track feed, veterinary, labour, maintenance, and utility costs without double-counting purchases
          </p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> Add Expense
        </Button>
      </div>

      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-muted-foreground">Total Operational Expenses</div>
            <div className="text-2xl font-bold mt-1">{formatINR(summary?.total_amount)}</div>
          </CardContent>
        </Card>
        <Card className="md:col-span-2">
          <CardHeader className="py-3">
            <CardTitle className="text-sm">Top Categories</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {(summary?.by_category || []).map((c: any) => (
              <Badge key={c.category} variant="secondary">
                {c.category}: {formatINR(c.amount)}
              </Badge>
            ))}
          </CardContent>
        </Card>
      </div>

      <div className="flex flex-wrap gap-3">
        <SelectField value={catFilter} onChange={(e) => setCatFilter(e.target.value)} className="w-56">
          <option value="">All Categories</option>
          {categories.filter((c) => c !== 'Goat purchase').map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </SelectField>
        <SelectField value={seasonFilter} onChange={(e) => setSeasonFilter(e.target.value)} className="w-56">
          <option value="">All Seasons</option>
          {seasons.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </SelectField>
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Code / Date</TableHead>
                <TableHead>Category</TableHead>
                <TableHead>Description</TableHead>
                <TableHead>Season / Cage</TableHead>
                <TableHead>Amount</TableHead>
                <TableHead className="text-right">Receipt / Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(expensesData?.items || []).map((e: any) => (
                <TableRow key={e.id}>
                  <TableCell>
                    <div className="font-mono text-xs">{e.expense_code}</div>
                    <div className="text-xs text-muted-foreground">{e.expense_date}</div>
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline">{e.category}</Badge>
                  </TableCell>
                  <TableCell>
                    <div>{e.description}</div>
                    <div className="text-xs text-muted-foreground">{e.recipient_name || e.payment_method}</div>
                  </TableCell>
                  <TableCell className="text-xs">
                    {e.season_name || '-'} / {e.cage_number || '-'}
                  </TableCell>
                  <TableCell className="font-semibold">{formatINR(e.amount)}</TableCell>
                  <TableCell className="text-right space-x-1">
                    <Button variant="ghost" size="sm" onClick={() => downloadReceipt(e.id, e.expense_code)}>
                      <FileDown className="h-4 w-4" /> PDF
                    </Button>
                    {e.source_type === 'manual' && (
                      <Button variant="ghost" size="icon" onClick={() => deleteExp(e.id)}>
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Record Farm Expense</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <Label>Date</Label>
              <Input type="date" value={form.expense_date} onChange={(e) => setForm({ ...form, expense_date: e.target.value })} />
            </div>
            <div>
              <Label>Category</Label>
              <SelectField value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {categories.filter((c) => c !== 'Goat purchase').map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </SelectField>
            </div>
            <div className="sm:col-span-2">
              <Label>Description</Label>
              <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="Concentrate feed bags" />
            </div>
            <div>
              <Label>Amount (INR)</Label>
              <Input type="number" step="0.01" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
            </div>
            <div>
              <Label>Payment Method</Label>
              <SelectField value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}>
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
                <option value="Bank Transfer">Bank Transfer</option>
              </SelectField>
            </div>
            <div>
              <Label>Season</Label>
              <SelectField value={form.season_id} onChange={(e) => setForm({ ...form, season_id: e.target.value })}>
                <option value="">Overall Farm</option>
                {seasons.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Cage</Label>
              <SelectField value={form.cage_id} onChange={(e) => setForm({ ...form, cage_id: e.target.value })}>
                <option value="">None</option>
                {cages.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.cage_number}
                  </option>
                ))}
              </SelectField>
            </div>
            <div className="sm:col-span-2">
              <Label>Notes</Label>
              <Textarea value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMut.mutate()} disabled={createMut.isPending}>
              Save Expense
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
