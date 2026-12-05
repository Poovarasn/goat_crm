import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Search } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Supplier } from '@/types'

export function SuppliersPage() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [open, setOpen] = useState(false)
  const [historyId, setHistoryId] = useState<number | null>(null)
  const [form, setForm] = useState({ name: '', phone: '', email: '', address: '', notes: '' })

  const { data: suppliers = [] } = useQuery<Supplier[]>({
    queryKey: ['suppliers', search],
    queryFn: async () => (await api.get(`/suppliers${search ? `?search=${encodeURIComponent(search)}` : ''}`)).data,
  })
  const { data: history } = useQuery({
    queryKey: ['supplier-history', historyId],
    queryFn: async () => (await api.get(`/suppliers/${historyId}/history`)).data,
    enabled: historyId !== null,
  })

  const createMut = useMutation({
    mutationFn: async () => (await api.post('/suppliers', form)).data,
    onSuccess: () => {
      setOpen(false)
      setForm({ name: '', phone: '', email: '', address: '', notes: '' })
      qc.invalidateQueries({ queryKey: ['suppliers'] })
    },
  })

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Supplier Management</h1>
          <p className="text-sm text-muted-foreground">Track goat suppliers, purchase values, payment history, and pending dues</p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> Add Supplier
        </Button>
      </div>

      <div className="relative max-w-md">
        <Search className="h-4 w-4 absolute left-3 top-2.5 text-muted-foreground" />
        <Input placeholder="Search supplier name or phone..." value={search} onChange={(e) => setSearch(e.target.value)} className="pl-9" />
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Code / Supplier</TableHead>
                <TableHead>Contact / Address</TableHead>
                <TableHead>Purchases</TableHead>
                <TableHead>Total Value</TableHead>
                <TableHead>Pending</TableHead>
                <TableHead className="text-right">History</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {suppliers.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>
                    <div className="font-semibold">{s.name}</div>
                    <div className="text-xs text-muted-foreground font-mono">{s.supplier_code}</div>
                  </TableCell>
                  <TableCell className="text-xs">
                    <div>{s.phone || '-'}</div>
                    <div className="text-muted-foreground">{s.address || '-'}</div>
                  </TableCell>
                  <TableCell>{s.total_purchases}</TableCell>
                  <TableCell className="font-medium">{formatINR(s.total_purchase_value)}</TableCell>
                  <TableCell>
                    <Badge variant={s.pending_payments > 0 ? 'warning' : 'success'}>{formatINR(s.pending_payments)}</Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <Button variant="outline" size="sm" onClick={() => setHistoryId(s.id)}>
                      View Ledger
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Add Supplier</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Supplier Name</Label>
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Phone</Label>
              <Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
            <div>
              <Label>Address</Label>
              <Textarea value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMut.mutate()}>Save Supplier</Button>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={historyId !== null} onOpenChange={(o) => !o && setHistoryId(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Supplier Ledger: {history?.supplier?.name}</DialogTitle>
          </DialogHeader>
          {history && (
            <div className="max-h-96 overflow-y-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Purchase</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead>Qty / Breed</TableHead>
                    <TableHead>Total</TableHead>
                    <TableHead>Paid</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {history.purchases.map((p: any) => (
                    <TableRow key={p.id}>
                      <TableCell>{p.purchase_code}</TableCell>
                      <TableCell>{p.purchase_date}</TableCell>
                      <TableCell>
                        {p.goat_quantity} {p.breed}
                      </TableCell>
                      <TableCell>{formatINR(p.total_amount)}</TableCell>
                      <TableCell>{formatINR(p.amount_paid)}</TableCell>
                      <TableCell>{p.payment_status}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
