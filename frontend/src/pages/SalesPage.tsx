import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { FileDown, Plus, Search } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Cage, Customer, Goat, PaginatedResponse, Season } from '@/types'

export function SalesPage() {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [selectedGoatIds, setSelectedGoatIds] = useState<number[]>([])
  const [goatFilter, setGoatFilter] = useState('')
  const [speciesFilter, setSpeciesFilter] = useState<'All' | 'Goat' | 'Sheep'>('All')
  const [minWeight, setMinWeight] = useState('')
  const [maxWeight, setMaxWeight] = useState('')
  const [discountPercent, setDiscountPercent] = useState('0')
  const [manualPrice, setManualPrice] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)

  const [form, setForm] = useState({
    customer_id: '',
    customer_name: '',
    customer_phone: '',
    customer_address: '',
    sale_date: new Date().toISOString().slice(0, 10),
    season_id: '',
    cage_id: '',
    pricing_method: 'per_goat',
    cage_count: '1',
    unit_price: '11500',
    custom_subtotal: '',
    discount: '0',
    transport_charges: '0',
    advance_received: '0',
    payment_method: 'Cash',
    notes: '',
  })

  const { data: salesData } = useQuery({
    queryKey: ['sales'],
    queryFn: async () => (await api.get('/sales?page_size=100')).data,
  })
  const { data: customers = [] } = useQuery<Customer[]>({
    queryKey: ['customers'],
    queryFn: async () => (await api.get('/customers')).data,
  })
  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })
  const { data: cages = [] } = useQuery<Cage[]>({
    queryKey: ['cages'],
    queryFn: async () => (await api.get('/cages')).data,
  })
  const { data: availableGoats } = useQuery<PaginatedResponse<Goat>>({
    queryKey: ['goats-available-sale'],
    queryFn: async () => (await api.get('/goats?include_sold=false&for_sale_only=true&page_size=200')).data,
  })
  const { data: pricingDefaults } = useQuery<Record<string, number>>({
    queryKey: ['pricing-defaults'],
    queryFn: async () => (await api.get('/settings/pricing-defaults')).data,
  })

  const toggleGoat = (id: number) => {
    setSelectedGoatIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  const allGoatsList = availableGoats?.items || []
  const selectedGoats = allGoatsList.filter((g) => selectedGoatIds.includes(g.id))

  const getSuggestedUnitPrice = (method: string, goatsSel: Goat[]): number | null => {
    if (!pricingDefaults) return null
    if (method !== 'per_kg' && method !== 'per_goat') return null
    const prefix = method === 'per_kg' ? 'price_per_kg' : 'price_per_animal'
    if (goatsSel.length === 0) {
      return pricingDefaults[`${prefix}_goat_mature`] ?? null
    }
    if (method === 'per_kg') {
      let totalW = 0
      let weightedSum = 0
      for (const g of goatsSel) {
        const sp = g.species === 'Sheep' ? 'sheep' : 'goat'
        const age = g.age_group === 'Kid' ? 'kid' : 'mature'
        const rate = pricingDefaults[`${prefix}_${sp}_${age}`] ?? 500
        const w = g.current_weight_kg || 1
        totalW += w
        weightedSum += rate * w
      }
      return totalW > 0 ? Math.round((weightedSum / totalW) * 100) / 100 : null
    }
    let sum = 0
    for (const g of goatsSel) {
      const sp = g.species === 'Sheep' ? 'sheep' : 'goat'
      const age = g.age_group === 'Kid' ? 'kid' : 'mature'
      sum += pricingDefaults[`${prefix}_${sp}_${age}`] ?? 12000
    }
    return Math.round((sum / goatsSel.length) * 100) / 100
  }

  useEffect(() => {
    if (manualPrice) return
    const suggested = getSuggestedUnitPrice(form.pricing_method, selectedGoats)
    if (suggested !== null) {
      setForm((prev) => ({ ...prev, unit_price: String(suggested) }))
    }
  }, [form.pricing_method, selectedGoatIds, pricingDefaults, manualPrice])
  const totalSelectedWeightKg = selectedGoats.reduce((sum, g) => sum + (g.current_weight_kg || 0), 0)
  const unitPriceNum = Number(form.unit_price || 0)
  const computedSubtotal =
    form.pricing_method === 'per_kg'
      ? Math.round(totalSelectedWeightKg * unitPriceNum * 100) / 100
      : form.pricing_method === 'per_goat'
        ? Math.round(selectedGoats.length * unitPriceNum * 100) / 100
        : form.pricing_method === 'per_cage'
          ? Math.round(Number(form.cage_count || 0) * unitPriceNum * 100) / 100
          : Number(form.custom_subtotal || 0)
  const discountNum = Math.min(Number(form.discount || 0), computedSubtotal)
  const transportNum = Number(form.transport_charges || 0)
  const computedNetTotal = Math.max(0, Math.round((computedSubtotal - discountNum + transportNum) * 100) / 100)

  const filteredGoats = allGoatsList.filter((g) => {
    if (form.season_id && g.season_id !== Number(form.season_id)) return false
    if (form.cage_id && g.current_cage_id !== Number(form.cage_id)) return false
    if (speciesFilter !== 'All' && g.species !== speciesFilter) return false
    const w = g.current_weight_kg || 0
    if (minWeight !== '' && w < Number(minWeight)) return false
    if (maxWeight !== '' && w > Number(maxWeight)) return false
    const q = goatFilter.trim().toLowerCase()
    if (!q) return true
    return (
      g.goat_code.toLowerCase().includes(q) ||
      (g.name || '').toLowerCase().includes(q) ||
      g.breed.toLowerCase().includes(q) ||
      g.species.toLowerCase().includes(q)
    )
  })

  const createMut = useMutation({
    mutationFn: async () =>
      (
        await api.post('/sales', {
          customer_id: form.customer_id ? Number(form.customer_id) : null,
          customer_name: form.customer_id ? null : form.customer_name,
          customer_phone: form.customer_phone || null,
          customer_address: form.customer_address || null,
          sale_date: form.sale_date,
          season_id: form.season_id ? Number(form.season_id) : null,
          cage_id: form.cage_id ? Number(form.cage_id) : null,
          pricing_method: form.pricing_method,
          goat_ids: selectedGoatIds,
          cage_count: Number(form.cage_count || 0),
          unit_price: Number(form.unit_price || 0),
          custom_subtotal: form.pricing_method === 'custom' ? Number(form.custom_subtotal || 0) : null,
          discount: Number(form.discount || 0),
          transport_charges: Number(form.transport_charges || 0),
          advance_received: Number(form.advance_received || 0),
          payment_method: form.payment_method,
          notes: form.notes || null,
          generate_invoice: true,
        })
      ).data,
    onSuccess: (created) => {
      setOpen(false)
      setSelectedGoatIds([])
      setErrorMsg(null)
      setFeedback(`Sale ${created.sale_code} recorded (${formatINR(created.final_amount)}). Invoice ${created.invoice_number} generated.`)
      qc.invalidateQueries({ queryKey: ['sales'] })
      qc.invalidateQueries({ queryKey: ['goats'] })
      qc.invalidateQueries({ queryKey: ['goats-available-sale'] })
      qc.invalidateQueries({ queryKey: ['invoices'] })
      qc.invalidateQueries({ queryKey: ['customers'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to record sale.'),
  })

  const downloadInvoicePdf = async (invoiceId: number, invoiceNum: string) => {
    const res = await api.get(`/invoices/${invoiceId}/pdf`, { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `${invoiceNum.replace(/\//g, '_')}.pdf`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Goat Sales</h1>
          <p className="text-sm text-muted-foreground">
            Per goat, per kg, per cage, and negotiated sales with automatic inventory &amp; invoice updates
          </p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> New Sale
        </Button>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Sale ID</TableHead>
                <TableHead>Date &amp; Customer</TableHead>
                <TableHead>Pricing Method</TableHead>
                <TableHead>Qty / Weight</TableHead>
                <TableHead>Final Amount</TableHead>
                <TableHead>Paid / Balance</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Invoice PDF</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(salesData?.items || []).map((s: any) => (
                <TableRow key={s.id}>
                  <TableCell>
                    <div className="font-semibold">{s.sale_code}</div>
                    <div className="text-xs text-muted-foreground">{s.invoice_number || '-'}</div>
                  </TableCell>
                  <TableCell>
                    <div>{s.customer_name}</div>
                    <div className="text-xs text-muted-foreground">{s.sale_date}</div>
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline" className="capitalize">
                      {s.pricing_method.replace('_', ' ')}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    {s.pricing_method === 'per_cage'
                      ? `${s.cage_count} cage(s)`
                      : `${s.quantity} goats (${s.total_weight_kg} kg)`}
                  </TableCell>
                  <TableCell className="font-semibold">{formatINR(s.final_amount)}</TableCell>
                  <TableCell className="text-xs">
                    <div>Paid: {formatINR(s.advance_received)}</div>
                    <div className="text-muted-foreground">Bal: {formatINR(s.balance_amount)}</div>
                  </TableCell>
                  <TableCell>
                    <Badge variant={s.payment_status === 'Paid' ? 'success' : s.payment_status === 'Partial' ? 'warning' : 'destructive'}>
                      {s.payment_status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    {s.invoice_id && (
                      <Button variant="ghost" size="sm" onClick={() => downloadInvoicePdf(s.invoice_id, s.invoice_number)}>
                        <FileDown className="h-4 w-4" /> PDF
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
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>Create Goat Sale &amp; Generate Invoice</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <Label>Sale Date</Label>
              <Input type="date" value={form.sale_date} onChange={(e) => setForm({ ...form, sale_date: e.target.value })} />
            </div>
            <div>
              <Label>Customer</Label>
              <SelectField value={form.customer_id} onChange={(e) => setForm({ ...form, customer_id: e.target.value })}>
                <option value="">-- New Customer --</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.phone})
                  </option>
                ))}
              </SelectField>
            </div>
            {!form.customer_id && (
              <div>
                <Label>New Customer Name</Label>
                <Input value={form.customer_name} onChange={(e) => setForm({ ...form, customer_name: e.target.value })} />
              </div>
            )}
            <div>
              <Label>Pricing Method</Label>
              <SelectField
                value={form.pricing_method}
                onChange={(e) => {
                  setManualPrice(false)
                  setForm({ ...form, pricing_method: e.target.value })
                }}
              >
                <option value="per_goat">Per Goat</option>
                <option value="per_kg">Per Kilogram (kg)</option>
                <option value="per_cage">Per Cage</option>
                <option value="custom">Custom Negotiated Amount</option>
              </SelectField>
            </div>
            {form.pricing_method === 'per_cage' && (
              <div>
                <Label>Number of Cages</Label>
                <Input type="number" value={form.cage_count} onChange={(e) => setForm({ ...form, cage_count: e.target.value })} />
              </div>
            )}
            {form.pricing_method === 'custom' ? (
              <div>
                <Label>Negotiated Subtotal (INR)</Label>
                <Input type="number" value={form.custom_subtotal} onChange={(e) => setForm({ ...form, custom_subtotal: e.target.value })} />
              </div>
            ) : (
              <div>
                <Label>
                  {form.pricing_method === 'per_kg'
                    ? 'Price per kg (INR)'
                    : form.pricing_method === 'per_cage'
                      ? 'Price per cage (INR)'
                      : 'Price per goat (INR)'}
                </Label>
                <Input
                  type="number"
                  value={form.unit_price}
                  onChange={(e) => {
                    setManualPrice(true)
                    setForm({ ...form, unit_price: e.target.value })
                  }}
                />
                {(form.pricing_method === 'per_kg' || form.pricing_method === 'per_goat') && (
                  <div className="mt-0.5 flex items-center justify-between text-[11px] text-muted-foreground">
                    <span>{manualPrice ? 'Custom override' : 'Auto from Settings (Species & Age)'}</span>
                    {manualPrice && (
                      <button
                        type="button"
                        onClick={() => setManualPrice(false)}
                        className="text-primary hover:underline"
                      >
                        Reset to Settings
                      </button>
                    )}
                  </div>
                )}
              </div>
            )}
            <div>
              <Label>Season (optional)</Label>
              <SelectField value={form.season_id} onChange={(e) => setForm({ ...form, season_id: e.target.value })}>
                <option value="">Auto from goats</option>
                {seasons.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Cage (optional)</Label>
              <SelectField value={form.cage_id} onChange={(e) => setForm({ ...form, cage_id: e.target.value })}>
                <option value="">Auto / Mixed</option>
                {cages.map((c) => {
                  const cageGoats = allGoatsList.filter(
                    (g) => g.current_cage_id === c.id && (!form.season_id || g.season_id === Number(form.season_id)),
                  )
                  const weights = cageGoats.map((g) => g.current_weight_kg || 0).filter((w) => w > 0)
                  const wtLabel =
                    weights.length > 0
                      ? ` · ${Math.min(...weights).toFixed(1)}–${Math.max(...weights).toFixed(1)} kg (${cageGoats.length})`
                      : ` (${cageGoats.length})`
                  return (
                    <option key={c.id} value={c.id}>
                      {c.cage_number}
                      {wtLabel}
                    </option>
                  )
                })}
              </SelectField>
            </div>
            <div>
              <Label>Discount (%)</Label>
              <Input
                type="number"
                step="0.01"
                min="0"
                max="100"
                value={discountPercent}
                onChange={(e) => {
                  const pct = Number(e.target.value || 0)
                  setDiscountPercent(e.target.value)
                  const discAmt = computedSubtotal > 0 ? ((computedSubtotal * pct) / 100).toFixed(2) : '0'
                  setForm({ ...form, discount: discAmt })
                }}
              />
            </div>
            <div>
              <Label>Discount (INR)</Label>
              <Input
                type="number"
                step="0.01"
                min="0"
                value={form.discount}
                onChange={(e) => {
                  const amt = Number(e.target.value || 0)
                  const pct = computedSubtotal > 0 ? ((amt / computedSubtotal) * 100).toFixed(2) : '0'
                  setDiscountPercent(pct)
                  setForm({ ...form, discount: e.target.value })
                }}
              />
            </div>
            <div>
              <Label>Transport Charges (INR)</Label>
              <Input type="number" value={form.transport_charges} onChange={(e) => setForm({ ...form, transport_charges: e.target.value })} />
            </div>
            <div>
              <Label>Advance / Paid (INR)</Label>
              <Input type="number" value={form.advance_received} onChange={(e) => setForm({ ...form, advance_received: e.target.value })} />
            </div>
            <div>
              <Label>Payment Method</Label>
              <SelectField value={form.payment_method} onChange={(e) => setForm({ ...form, payment_method: e.target.value })}>
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
                <option value="Bank Transfer">Bank Transfer</option>
              </SelectField>
            </div>
          </div>

          <div className="mt-3 space-y-2">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Label className="mb-0">
                  Select Livestock for Sale ({selectedGoatIds.length} selected · {totalSelectedWeightKg.toFixed(1)} kg){' '}
                  <span className="text-xs font-normal text-muted-foreground">({filteredGoats.length} shown)</span>
                </Label>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                <SelectField
                  value={speciesFilter}
                  onChange={(e) => setSpeciesFilter(e.target.value as 'All' | 'Goat' | 'Sheep')}
                  className="h-9 w-full text-xs"
                >
                  <option value="All">All Species</option>
                  <option value="Goat">Goat</option>
                  <option value="Sheep">Sheep</option>
                </SelectField>
                <Input
                  type="number"
                  step="0.5"
                  min="0"
                  value={minWeight}
                  onChange={(e) => setMinWeight(e.target.value)}
                  placeholder="Min kg"
                  className="h-9 w-full text-xs"
                />
                <Input
                  type="number"
                  step="0.5"
                  min="0"
                  value={maxWeight}
                  onChange={(e) => setMaxWeight(e.target.value)}
                  placeholder="Max kg"
                  className="h-9 w-full text-xs"
                />
                <div className="relative w-full">
                  <Search className="h-3.5 w-3.5 absolute left-2.5 top-2.5 text-muted-foreground" />
                  <Input
                    value={goatFilter}
                    onChange={(e) => setGoatFilter(e.target.value)}
                    placeholder="Number or name..."
                    className="pl-8 h-9 w-full text-xs"
                  />
                </div>
              </div>
            </div>

            <div className="max-h-44 overflow-y-auto border rounded-lg p-2 grid grid-cols-2 sm:grid-cols-4 gap-1.5">
              {filteredGoats.map((g) => {
                const sp = g.species === 'Sheep' ? 'sheep' : 'goat'
                const age = g.age_group === 'Kid' ? 'kid' : 'mature'
                const rateKg = pricingDefaults?.[`price_per_kg_${sp}_${age}`] ?? 500
                const sellingPrice =
                  form.pricing_method === 'per_kg'
                    ? (g.current_weight_kg || 0) * unitPriceNum
                    : form.pricing_method === 'per_goat'
                      ? unitPriceNum
                      : (g.current_weight_kg || 0) * rateKg
                return (
                  <label
                    key={g.id}
                    title={`${g.goat_code}${g.name ? ` (${g.name})` : ''} · ${g.breed} · ${g.current_weight_kg}kg · Purchase: ${formatINR(g.purchase_price || 0)} · Selling: ${formatINR(sellingPrice)}`}
                    className={`flex items-center gap-1.5 p-1.5 rounded border text-xs cursor-pointer ${
                      selectedGoatIds.includes(g.id) ? 'bg-primary/10 border-primary' : 'hover:bg-muted/50'
                    }`}
                  >
                    <input type="checkbox" checked={selectedGoatIds.includes(g.id)} onChange={() => toggleGoat(g.id)} />
                    <span className="truncate">
                      {g.goat_code}{g.name ? ` (${g.name})` : ''} · {g.current_weight_kg}kg
                    </span>
                  </label>
                )
              })}
              {filteredGoats.length === 0 && (
                <div className="col-span-full py-3 text-center text-xs text-muted-foreground">
                  No goats match "{goatFilter}"
                </div>
              )}
            </div>

            {/* Live Price Calculation Summary */}
            <div className="rounded-lg border bg-muted/30 p-3 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
                <span>
                  Subtotal: <strong>{formatINR(computedSubtotal)}</strong>
                  {form.pricing_method === 'per_kg' && (
                    <span className="text-muted-foreground ml-1">
                      ({totalSelectedWeightKg.toFixed(1)} kg × {formatINR(unitPriceNum)}/kg)
                    </span>
                  )}
                </span>
                <span>
                  Discount: <strong className="text-amber-600">-{formatINR(discountNum)}</strong>
                </span>
                <span>
                  Transport: <strong>+{formatINR(transportNum)}</strong>
                </span>
                <span className="text-sm">
                  Net Total: <strong className="text-emerald-600 dark:text-emerald-400">{formatINR(computedNetTotal)}</strong>
                </span>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="h-7 text-xs"
                onClick={() => setForm({ ...form, advance_received: String(computedNetTotal) })}
              >
                Set Paid = {formatINR(computedNetTotal)}
              </Button>
            </div>
          </div>

          <div className="mt-2">
            <Label>Notes</Label>
            <Textarea value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>

          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMut.mutate()} disabled={createMut.isPending}>
              {createMut.isPending ? 'Confirming...' : 'Confirm Sale & Generate Invoice'}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
