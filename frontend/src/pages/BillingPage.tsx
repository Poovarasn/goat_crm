import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CreditCard, FileDown, Printer } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

export function BillingPage() {
  const qc = useQueryClient()
  const [payInv, setPayInv] = useState<any | null>(null)
  const [payAmount, setPayAmount] = useState('')
  const [payMethod, setPayMethod] = useState('UPI')
  const [payRef, setPayRef] = useState('')
  const [feedback, setFeedback] = useState<string | null>(null)

  const { data: invoicesData } = useQuery({
    queryKey: ['invoices'],
    queryFn: async () => (await api.get('/invoices?page_size=100')).data,
  })
  const { data: payments = [] } = useQuery<any[]>({
    queryKey: ['payments'],
    queryFn: async () => (await api.get('/payments')).data,
  })

  const payMut = useMutation({
    mutationFn: async () => {
      if (!payInv) return
      return (
        await api.post('/payments', {
          payment_type: payInv.sale_id ? 'customer_receipt' : 'supplier_payment',
          payment_date: new Date().toISOString().slice(0, 10),
          amount: Number(payAmount),
          payment_method: payMethod,
          reference_number: payRef || null,
          customer_id: payInv.customer_id,
          supplier_id: payInv.supplier_id,
          sale_id: payInv.sale_id,
          purchase_id: payInv.purchase_id,
          invoice_id: payInv.id,
        })
      ).data
    },
    onSuccess: (res) => {
      setPayInv(null)
      setPayAmount('')
      setPayRef('')
      setFeedback(`Payment ${res.payment_code} recorded successfully.`)
      qc.invalidateQueries({ queryKey: ['invoices'] })
      qc.invalidateQueries({ queryKey: ['payments'] })
      qc.invalidateQueries({ queryKey: ['sales'] })
      qc.invalidateQueries({ queryKey: ['purchases'] })
    },
  })

  const openPdf = async (id: number, number: string, download: boolean) => {
    const res = await api.get(`/invoices/${id}/pdf`, { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    if (download) {
      const a = document.createElement('a')
      a.href = url
      a.download = `${number.replace(/\//g, '_')}.pdf`
      a.click()
    } else {
      window.open(url, '_blank')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Billing, Invoices &amp; Payments</h1>
        <p className="text-sm text-muted-foreground">
          Generate PDF invoices, purchase bills, payment receipts, and track outstanding dues
        </p>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}

      <Tabs defaultValue="invoices">
        <TabsList>
          <TabsTrigger value="invoices">Invoices &amp; Purchase Bills</TabsTrigger>
          <TabsTrigger value="payments">Payment Ledger</TabsTrigger>
        </TabsList>

        <TabsContent value="invoices">
          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Invoice No.</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Date / FY</TableHead>
                    <TableHead>Party</TableHead>
                    <TableHead>Grand Total</TableHead>
                    <TableHead>Paid / Due</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(invoicesData?.items || []).map((inv: any) => (
                    <TableRow key={inv.id}>
                      <TableCell className="font-mono text-xs font-semibold">{inv.invoice_number}</TableCell>
                      <TableCell className="capitalize text-xs">{inv.invoice_type.replace('_', ' ')}</TableCell>
                      <TableCell className="text-xs">
                        <div>{inv.invoice_date}</div>
                        <div className="text-muted-foreground">FY {inv.financial_year}</div>
                      </TableCell>
                      <TableCell>{inv.party_name}</TableCell>
                      <TableCell className="font-semibold">{formatINR(inv.grand_total)}</TableCell>
                      <TableCell className="text-xs">
                        <div>Paid: {formatINR(inv.amount_paid)}</div>
                        <div className="text-muted-foreground">Due: {formatINR(inv.balance_due)}</div>
                      </TableCell>
                      <TableCell>
                        <Badge variant={inv.payment_status === 'Paid' ? 'success' : inv.payment_status === 'Partial' ? 'warning' : 'destructive'}>
                          {inv.payment_status}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right space-x-1">
                        <Button variant="ghost" size="sm" onClick={() => openPdf(inv.id, inv.invoice_number, false)}>
                          <Printer className="h-4 w-4" /> Print
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => openPdf(inv.id, inv.invoice_number, true)}>
                          <FileDown className="h-4 w-4" /> PDF
                        </Button>
                        {inv.balance_due > 0 && (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              setPayInv(inv)
                              setPayAmount(String(inv.balance_due))
                            }}
                          >
                            <CreditCard className="h-3.5 w-3.5" /> Pay
                          </Button>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="payments">
          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Payment Code</TableHead>
                    <TableHead>Date</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Party</TableHead>
                    <TableHead>Method</TableHead>
                    <TableHead>Amount</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {payments.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell className="font-mono text-xs">{p.payment_code}</TableCell>
                      <TableCell>{p.payment_date}</TableCell>
                      <TableCell className="capitalize text-xs">{p.payment_type.replace('_', ' ')}</TableCell>
                      <TableCell>{p.party_name}</TableCell>
                      <TableCell>{p.payment_method}</TableCell>
                      <TableCell className="font-semibold">{formatINR(p.amount)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <Dialog open={payInv !== null} onOpenChange={(o) => !o && setPayInv(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Record Payment for {payInv?.invoice_number}</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Amount (INR)</Label>
              <Input type="number" step="0.01" value={payAmount} onChange={(e) => setPayAmount(e.target.value)} />
            </div>
            <div>
              <Label>Payment Method</Label>
              <SelectField value={payMethod} onChange={(e) => setPayMethod(e.target.value)}>
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
                <option value="Bank Transfer">Bank Transfer</option>
                <option value="Cheque">Cheque</option>
              </SelectField>
            </div>
            <div>
              <Label>Reference Number</Label>
              <Input value={payRef} onChange={(e) => setPayRef(e.target.value)} placeholder="UTR / Transaction ID" />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setPayInv(null)}>
              Cancel
            </Button>
            <Button onClick={() => payMut.mutate()} disabled={payMut.isPending}>
              Record Payment
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
