import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Upload } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Cage, Season, Supplier } from '@/types'

export function PurchasesPage() {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)

  const [form, setForm] = useState({
    purchase_date: new Date().toISOString().slice(0, 10),
    supplier_id: '',
    supplier_name: '',
    supplier_phone: '',
    supplier_address: '',
    season_id: '',
    cage_id: '',
    goat_quantity: '20',
    species: 'Goat',
    breed: 'Boer Cross',
    male_quantity: '10',
    female_quantity: '10',
    avg_weight_kg: '12',
    unit_price: '5000',
    target_weight_kg: '25',
    discount_percent: '0',
    discount: '0',
    transport_expense: '2500',
    other_expense: '500',
    amount_paid: '103000',
    payment_method: 'Bank Transfer',
    auto_generate_goats: true,
    goat_id_prefix: 'G',
    override_capacity: false,
    notes: '',
  })

  const { data: purchasesData, isLoading } = useQuery({
    queryKey: ['purchases'],
    queryFn: async () => (await api.get('/purchases?page_size=100')).data,
  })
  const { data: suppliers = [] } = useQuery<Supplier[]>({
    queryKey: ['suppliers'],
    queryFn: async () => (await api.get('/suppliers')).data,
  })
  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })
  const { data: cages = [] } = useQuery<Cage[]>({
    queryKey: ['cages'],
    queryFn: async () => (await api.get('/cages')).data,
  })

  const createMut = useMutation({
    mutationFn: async () =>
      (
        await api.post('/purchases', {
          purchase_date: form.purchase_date,
          supplier_id: form.supplier_id ? Number(form.supplier_id) : null,
          supplier_name: form.supplier_id ? null : form.supplier_name,
          supplier_phone: form.supplier_phone || null,
          supplier_address: form.supplier_address || null,
          season_id: form.season_id ? Number(form.season_id) : null,
          cage_id: form.cage_id ? Number(form.cage_id) : null,
          goat_quantity: Number(form.goat_quantity),
          species: form.species,
          breed: form.breed,
          male_quantity: Number(form.male_quantity),
          female_quantity: Number(form.female_quantity),
          avg_weight_kg: Number(form.avg_weight_kg),
          unit_price: Number(form.unit_price),
          target_weight_kg: Number(form.target_weight_kg),
          discount_percent: Number(form.discount_percent || 0),
          discount: Number(form.discount || 0),
          transport_expense: Number(form.transport_expense),
          other_expense: Number(form.other_expense),
          amount_paid: Number(form.amount_paid),
          payment_method: form.payment_method,
          auto_generate_goats: form.auto_generate_goats,
          goat_id_prefix: form.goat_id_prefix,
          override_capacity: form.override_capacity,
          notes: form.notes || null,
        })
      ).data,
    onSuccess: (created) => {
      setOpen(false)
      setErrorMsg(null)
      setFeedback(
        `Saved ${created.purchase_code} (${formatINR(created.total_amount)}). Generated ${created.generated_goat_count} goat(s).`
      )
      qc.invalidateQueries({ queryKey: ['purchases'] })
      qc.invalidateQueries({ queryKey: ['goats'] })
      qc.invalidateQueries({ queryKey: ['cages'] })
      qc.invalidateQueries({ queryKey: ['suppliers'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Purchase creation failed.'),
  })

  const uploadAttachment = async (purchaseId: number, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    await api.post(`/purchases/${purchaseId}/attachment`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    qc.invalidateQueries({ queryKey: ['purchases'] })
    setFeedback('Purchase invoice attachment uploaded.')
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Goat Purchases</h1>
          <p className="text-sm text-muted-foreground">
            Record bulk or individual goat purchases with automatic Goat ID &amp; QR code generation
          </p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> New Purchase
        </Button>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Purchase ID</TableHead>
                <TableHead>Date &amp; Supplier</TableHead>
                <TableHead>Batch Details</TableHead>
                <TableHead>Total Amount</TableHead>
                <TableHead>Paid / Pending</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Attachment</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading ? (
                <TableRow>
                  <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">
                    Loading purchases...
                  </TableCell>
                </TableRow>
              ) : (
                (purchasesData?.items || []).map((p: any) => (
                  <TableRow key={p.id}>
                    <TableCell>
                      <div className="font-semibold">{p.purchase_code}</div>
                      <div className="text-xs text-muted-foreground">{p.generated_goat_count} goat IDs</div>
                    </TableCell>
                    <TableCell>
                      <div>{p.supplier_name}</div>
                      <div className="text-xs text-muted-foreground">{p.purchase_date}</div>
                    </TableCell>
                    <TableCell>
                      <div>
                        {p.goat_quantity} &times; {p.species || 'Goat'} ({p.breed}) · {p.male_quantity}M / {p.female_quantity}F
                      </div>
                      <div className="text-xs text-muted-foreground">
                        Avg {p.avg_weight_kg} kg @ {formatINR(p.unit_price)}
                      </div>
                    </TableCell>
                    <TableCell className="font-semibold">{formatINR(p.total_amount)}</TableCell>
                    <TableCell>
                      <div className="text-xs">Paid: {formatINR(p.amount_paid)}</div>
                      <div className="text-xs text-muted-foreground">Due: {formatINR(p.pending_amount)}</div>
                    </TableCell>
                    <TableCell>
                      <Badge variant={p.payment_status === 'Paid' ? 'success' : p.payment_status === 'Partial' ? 'warning' : 'destructive'}>
                        {p.payment_status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      <label className="inline-flex items-center gap-1 text-xs text-primary cursor-pointer hover:underline">
                        <Upload className="h-3.5 w-3.5" /> {p.invoice_attachment_id ? 'Replace' : 'Upload Bill'}
                        <input type="file" className="hidden" onChange={(e) => uploadAttachment(p.id, e)} />
                      </label>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>Record Goat Purchase (Backend Auto-Calculation)</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <Label>Purchase Date</Label>
              <Input type="date" value={form.purchase_date} onChange={(e) => setForm({ ...form, purchase_date: e.target.value })} />
            </div>
            <div>
              <Label>Existing Supplier</Label>
              <SelectField value={form.supplier_id} onChange={(e) => setForm({ ...form, supplier_id: e.target.value })}>
                <option value="">-- New Supplier --</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
            </div>
            {!form.supplier_id && (
              <div>
                <Label>New Supplier Name</Label>
                <Input value={form.supplier_name} onChange={(e) => setForm({ ...form, supplier_name: e.target.value })} placeholder="Supplier Name" />
              </div>
            )}
            <div>
              <Label>Season</Label>
              <SelectField value={form.season_id} onChange={(e) => setForm({ ...form, season_id: e.target.value })}>
                <option value="">Unassigned</option>
                {seasons.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Assign to Cage</Label>
              <SelectField value={form.cage_id} onChange={(e) => setForm({ ...form, cage_id: e.target.value })}>
                <option value="">Unassigned</option>
                {cages.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.cage_number} (Avail: {c.available_capacity})
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Species</Label>
              <SelectField value={form.species} onChange={(e) => setForm({ ...form, species: e.target.value })}>
                <option value="Goat">Goat</option>
                <option value="Sheep">Sheep</option>
              </SelectField>
            </div>
            <div>
              <Label>Breed</Label>
              <Input value={form.breed} onChange={(e) => setForm({ ...form, breed: e.target.value })} />
            </div>
            <div>
              <Label>Goat Quantity</Label>
              <Input type="number" value={form.goat_quantity} onChange={(e) => setForm({ ...form, goat_quantity: e.target.value })} />
            </div>
            <div>
              <Label>Male Qty</Label>
              <Input type="number" value={form.male_quantity} onChange={(e) => setForm({ ...form, male_quantity: e.target.value })} />
            </div>
            <div>
              <Label>Female Qty</Label>
              <Input type="number" value={form.female_quantity} onChange={(e) => setForm({ ...form, female_quantity: e.target.value })} />
            </div>
            <div>
              <Label>Avg Purchase Weight (kg)</Label>
              <Input type="number" step="0.1" value={form.avg_weight_kg} onChange={(e) => setForm({ ...form, avg_weight_kg: e.target.value })} />
            </div>
            <div>
              <Label>Price per Goat (INR)</Label>
              <Input type="number" value={form.unit_price} onChange={(e) => setForm({ ...form, unit_price: e.target.value })} />
            </div>
            <div>
              <Label>Target Weight (kg)</Label>
              <Input type="number" step="0.1" value={form.target_weight_kg} onChange={(e) => setForm({ ...form, target_weight_kg: e.target.value })} />
            </div>
            <div>
              <Label>Transport Expense (INR)</Label>
              <Input type="number" value={form.transport_expense} onChange={(e) => setForm({ ...form, transport_expense: e.target.value })} />
            </div>
            <div>
              <Label>Other Expense (INR)</Label>
              <Input type="number" value={form.other_expense} onChange={(e) => setForm({ ...form, other_expense: e.target.value })} />
            </div>
            <div>
              <Label>Discount (%)</Label>
              <Input
                type="number"
                step="0.01"
                min="0"
                max="100"
                value={form.discount_percent}
                onChange={(e) => {
                  const pct = Number(e.target.value || 0)
                  const subtotal = Number(form.goat_quantity || 0) * Number(form.unit_price || 0)
                  const discAmt = subtotal > 0 ? ((subtotal * pct) / 100).toFixed(2) : '0'
                  setForm({ ...form, discount_percent: e.target.value, discount: discAmt })
                }}
              />
            </div>
            <div>
              <Label>Discount Amount (INR)</Label>
              <Input
                type="number"
                step="0.01"
                min="0"
                value={form.discount}
                onChange={(e) => {
                  const amt = Number(e.target.value || 0)
                  const subtotal = Number(form.goat_quantity || 0) * Number(form.unit_price || 0)
                  const pct = subtotal > 0 ? ((amt / subtotal) * 100).toFixed(2) : '0'
                  setForm({ ...form, discount: e.target.value, discount_percent: pct })
                }}
              />
            </div>
            <div>
              <Label>Amount Paid (INR)</Label>
              <Input type="number" value={form.amount_paid} onChange={(e) => setForm({ ...form, amount_paid: e.target.value })} />
            </div>
            <div>
              <Label>Payment Method</Label>
              <SelectField value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}>
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
                <option value="Bank Transfer">Bank Transfer</option>
                <option value="Cheque">Cheque</option>
              </SelectField>
            </div>
            <div>
              <Label>Goat ID Prefix</Label>
              <Input value={form.goat_id_prefix} onChange={(e) => setForm({ ...form, goat_id_prefix: e.target.value })} />
            </div>
            <div className="flex items-center gap-2 pt-5">
              <input
                id="autoGenGoats"
                type="checkbox"
                checked={form.auto_generate_goats}
                onChange={(e) => setForm({ ...form, auto_generate_goats: e.target.checked })}
              />
              <Label htmlFor="autoGenGoats">Auto-generate Goat IDs &amp; QR Codes</Label>
            </div>
            <div className="sm:col-span-3">
              <Label>Notes</Label>
              <Textarea value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
            </div>
          </div>
          <p className="text-xs text-muted-foreground mt-2">
            Total purchase investment &amp; payment status are calculated automatically by the Python backend.
          </p>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMut.mutate()} disabled={createMut.isPending}>
              {createMut.isPending ? 'Processing...' : 'Confirm Purchase'}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
