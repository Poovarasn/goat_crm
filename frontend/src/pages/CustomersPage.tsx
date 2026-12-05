import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MessageCircle, Plus, Search } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Customer } from '@/types'

export function CustomersPage() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [open, setOpen] = useState(false)
  const [historyId, setHistoryId] = useState<number | null>(null)
  const [form, setForm] = useState({ name: '', phone: '', whatsapp_number: '', email: '', address: '', notes: '' })

  const { data: customers = [] } = useQuery<Customer[]>({
    queryKey: ['customers', search],
    queryFn: async () => (await api.get(`/customers${search ? `?search=${encodeURIComponent(search)}` : ''}`)).data,
  })
  const { data: history } = useQuery({
    queryKey: ['customer-history', historyId],
    queryFn: async () => (await api.get(`/customers/${historyId}/history`)).data,
    enabled: historyId !== null,
  })

  const createMut = useMutation({
    mutationFn: async () => (await api.post('/customers', form)).data,
    onSuccess: () => {
      setOpen(false)
      setForm({ name: '', phone: '', whatsapp_number: '', email: '', address: '', notes: '' })
      qc.invalidateQueries({ queryKey: ['customers'] })
    },
  })

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Customer Management</h1>
          <p className="text-sm text-muted-foreground">Buyers database, purchase history, pending dues, and WhatsApp contact</p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> Add Customer
        </Button>
      </div>

      <div className="relative max-w-md">
        <Search className="h-4 w-4 absolute left-3 top-2.5 text-muted-foreground" />
        <Input placeholder="Search customer name, phone..." value={search} onChange={(e) => setSearch(e.target.value)} className="pl-9" />
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Code / Name</TableHead>
                <TableHead>Phone / Address</TableHead>
                <TableHead>Orders</TableHead>
                <TableHead>Total Purchases</TableHead>
                <TableHead>Outstanding</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {customers.map((c) => (
                <TableRow key={c.id}>
                  <TableCell>
                    <div className="font-semibold">{c.name}</div>
                    <div className="text-xs text-muted-foreground font-mono">{c.customer_code}</div>
                  </TableCell>
                  <TableCell className="text-xs">
                    <div>{c.phone || '-'}</div>
                    <div className="text-muted-foreground">{c.address || '-'}</div>
                  </TableCell>
                  <TableCell>{c.total_orders}</TableCell>
                  <TableCell className="font-medium">{formatINR(c.total_purchase_amount)}</TableCell>
                  <TableCell>
                    <Badge variant={c.outstanding_amount > 0 ? 'destructive' : 'success'}>
                      {formatINR(c.outstanding_amount)}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right space-x-1">
                    {c.whatsapp_link && (
                      <a href={c.whatsapp_link} target="_blank" rel="noreferrer">
                        <Button variant="ghost" size="sm">
                          <MessageCircle className="h-4 w-4 text-emerald-600" /> WhatsApp
                        </Button>
                      </a>
                    )}
                    <Button variant="outline" size="sm" onClick={() => setHistoryId(c.id)}>
                      History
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
            <DialogTitle>Add Customer</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Name</Label>
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label>Phone</Label>
              <Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
            <div>
              <Label>WhatsApp Number</Label>
              <Input value={form.whatsapp_number} onChange={(e) => setForm({ ...form, whatsapp_number: e.target.value })} />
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
            <Button onClick={() => createMut.mutate()}>Save Customer</Button>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={historyId !== null} onOpenChange={(o) => !o && setHistoryId(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Customer History: {history?.customer?.name}</DialogTitle>
          </DialogHeader>
          {history && (
            <div className="space-y-3 max-h-96 overflow-y-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Sale</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead>Final</TableHead>
                    <TableHead>Balance</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {history.sales.map((s: any) => (
                    <TableRow key={s.id}>
                      <TableCell>{s.sale_code}</TableCell>
                      <TableCell>{s.sale_date}</TableCell>
                      <TableCell>{formatINR(s.final_amount)}</TableCell>
                      <TableCell>{formatINR(s.balance_amount)}</TableCell>
                      <TableCell>{s.payment_status}</TableCell>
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
