import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRightLeft, Plus } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { useAuth } from '@/contexts/AuthContext'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Cage, Goat, PaginatedResponse } from '@/types'

export function CagesPage() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const [addOpen, setAddOpen] = useState(false)
  const [transferOpen, setTransferOpen] = useState(false)
  const [selectedCageId, setSelectedCageId] = useState<number | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [cageForm, setCageForm] = useState({
    cage_number: '',
    name: '',
    shed_name: 'Main Shed',
    max_capacity: '25',
    purchase_cost: '18000',
    maintenance_notes: '',
  })

  const [transferForm, setTransferForm] = useState({
    goat_ids_text: '',
    to_cage_id: '',
    transfer_date: new Date().toISOString().slice(0, 10),
    reason: 'Weight grouping',
    override_capacity: false,
  })

  const { data: cages = [] } = useQuery<Cage[]>({
    queryKey: ['cages'],
    queryFn: async () => (await api.get('/cages')).data,
  })
  const { data: transfers = [] } = useQuery<any[]>({
    queryKey: ['cage-transfers'],
    queryFn: async () => (await api.get('/cages/transfers')).data,
  })
  const { data: liveGoats } = useQuery<PaginatedResponse<Goat>>({
    queryKey: ['goats-live-for-transfer'],
    queryFn: async () => (await api.get('/goats?include_sold=false&page_size=200')).data,
  })
  const { data: cageDetails } = useQuery({
    queryKey: ['cage-details', selectedCageId],
    queryFn: async () => (await api.get(`/cages/${selectedCageId}/details`)).data,
    enabled: selectedCageId !== null,
  })

  const createMut = useMutation({
    mutationFn: async () =>
      (
        await api.post('/cages', {
          cage_number: cageForm.cage_number,
          name: cageForm.name,
          shed_name: cageForm.shed_name,
          max_capacity: Number(cageForm.max_capacity),
          purchase_cost: Number(cageForm.purchase_cost),
          maintenance_notes: cageForm.maintenance_notes || null,
        })
      ).data,
    onSuccess: () => {
      setAddOpen(false)
      setErrorMsg(null)
      setFeedback('Cage created successfully.')
      qc.invalidateQueries({ queryKey: ['cages'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to create cage.'),
  })

  const transferMut = useMutation({
    mutationFn: async () => {
      const codes = transferForm.goat_ids_text
        .split(/[,\s]+/)
        .map((s) => s.trim().toUpperCase())
        .filter(Boolean)
      const all = liveGoats?.items || []
      const ids = all.filter((g) => codes.includes(g.goat_code.toUpperCase())).map((g) => g.id)
      if (ids.length === 0) throw new Error('No matching live Goat IDs found (e.g. SG0001, SG0002).')
      return (
        await api.post('/cages/transfer', {
          goat_ids: ids,
          to_cage_id: Number(transferForm.to_cage_id),
          transfer_date: transferForm.transfer_date,
          reason: transferForm.reason,
          override_capacity: transferForm.override_capacity,
        })
      ).data
    },
    onSuccess: (res) => {
      setTransferOpen(false)
      setErrorMsg(null)
      setFeedback(res.message)
      qc.invalidateQueries({ queryKey: ['cages'] })
      qc.invalidateQueries({ queryKey: ['cage-transfers'] })
      qc.invalidateQueries({ queryKey: ['goats'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || err.message || 'Transfer failed.'),
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Cage &amp; Shed Management</h1>
          <p className="text-sm text-muted-foreground">
            Monitor occupancy, enforce capacity rules, transfer goats, and inspect cage-wise financials
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setTransferOpen(true)}>
            <ArrowRightLeft className="h-4 w-4" /> Transfer Goats
          </Button>
          <Button onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> Add Cage
          </Button>
        </div>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      {/* Visual Cage Occupancy Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {cages.map((c) => {
          const over = c.current_goat_count > c.max_capacity
          return (
            <Card key={c.id} className="hover:border-primary/50 transition-colors cursor-pointer" onClick={() => setSelectedCageId(c.id)}>
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">
                    {c.cage_number} &bull; {c.name}
                  </CardTitle>
                  <Badge variant={over ? 'destructive' : c.available_capacity === 0 ? 'warning' : 'success'}>
                    {c.current_goat_count} / {c.max_capacity}
                  </Badge>
                </div>
                <div className="text-xs text-muted-foreground">{c.shed_name || 'Main Shed'}</div>
              </CardHeader>
              <CardContent className="space-y-2.5">
                <div className="w-full h-2.5 rounded-full bg-muted overflow-hidden">
                  <div
                    className={`h-full transition-all ${over ? 'bg-destructive' : 'bg-primary'}`}
                    style={{ width: `${Math.min(100, c.occupancy_pct)}%` }}
                  />
                </div>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div>
                    <span className="text-muted-foreground block">Available</span>
                    <strong>{c.available_capacity} slots</strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground block">Avg Weight</span>
                    <strong>{c.avg_weight_kg} kg</strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground block">Expenses</span>
                    <strong>{formatINR(c.total_expenses)}</strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground block">Sales</span>
                    <strong>{formatINR(c.total_sales_revenue)}</strong>
                  </div>
                </div>
              </CardContent>
            </Card>
          )
        })}
      </div>

      {/* Transfer History */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Cage Transfers</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Date</TableHead>
                <TableHead>Goat ID</TableHead>
                <TableHead>From</TableHead>
                <TableHead>To</TableHead>
                <TableHead>Reason</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {transfers.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="text-center py-6 text-muted-foreground">
                    No cage transfers recorded yet.
                  </TableCell>
                </TableRow>
              ) : (
                transfers.map((t) => (
                  <TableRow key={t.id}>
                    <TableCell>{t.transfer_date}</TableCell>
                    <TableCell className="font-medium">{t.goat_code}</TableCell>
                    <TableCell>{t.from_cage_label}</TableCell>
                    <TableCell>{t.to_cage_label}</TableCell>
                    <TableCell>{t.reason || '-'}</TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Add Cage Dialog */}
      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Add New Cage / Pen</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Cage Number</Label>
              <Input value={cageForm.cage_number} onChange={(e) => setCageForm({ ...cageForm, cage_number: e.target.value })} placeholder="C-11" />
            </div>
            <div>
              <Label>Cage Name</Label>
              <Input value={cageForm.name} onChange={(e) => setCageForm({ ...cageForm, name: e.target.value })} placeholder="Pen 11" />
            </div>
            <div>
              <Label>Shed Name</Label>
              <Input value={cageForm.shed_name} onChange={(e) => setCageForm({ ...cageForm, shed_name: e.target.value })} />
            </div>
            <div>
              <Label>Maximum Capacity</Label>
              <Input type="number" value={cageForm.max_capacity} onChange={(e) => setCageForm({ ...cageForm, max_capacity: e.target.value })} />
            </div>
            <div>
              <Label>Purchase / Setup Cost (INR)</Label>
              <Input type="number" value={cageForm.purchase_cost} onChange={(e) => setCageForm({ ...cageForm, purchase_cost: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMut.mutate()} disabled={createMut.isPending}>
              Save Cage
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Transfer Dialog */}
      <Dialog open={transferOpen} onOpenChange={setTransferOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Transfer Goats Between Cages</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Goat IDs (comma-separated, e.g. SG0016, SG0017)</Label>
              <Input
                value={transferForm.goat_ids_text}
                onChange={(e) => setTransferForm({ ...transferForm, goat_ids_text: e.target.value })}
                placeholder="SG0016, SG0017"
              />
            </div>
            <div>
              <Label>Destination Cage</Label>
              <SelectField value={transferForm.to_cage_id} onChange={(e) => setTransferForm({ ...transferForm, to_cage_id: e.target.value })}>
                <option value="">Select target cage...</option>
                {cages.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.cage_number} - {c.name} ({c.current_goat_count}/{c.max_capacity})
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Transfer Date</Label>
              <Input type="date" value={transferForm.transfer_date} onChange={(e) => setTransferForm({ ...transferForm, transfer_date: e.target.value })} />
            </div>
            <div>
              <Label>Reason</Label>
              <Input value={transferForm.reason} onChange={(e) => setTransferForm({ ...transferForm, reason: e.target.value })} />
            </div>
            {user?.role === 'admin' && (
              <div className="flex items-center gap-2 pt-1">
                <input
                  id="overrideCap"
                  type="checkbox"
                  checked={transferForm.override_capacity}
                  onChange={(e) => setTransferForm({ ...transferForm, override_capacity: e.target.checked })}
                />
                <Label htmlFor="overrideCap">Administrator Override (allow exceeding max capacity)</Label>
              </div>
            )}
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setTransferOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => transferMut.mutate()} disabled={transferMut.isPending}>
              Confirm Transfer
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Cage Details Dialog */}
      <Dialog open={selectedCageId !== null} onOpenChange={(o) => !o && setSelectedCageId(null)}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {cageDetails?.cage?.cage_number} &bull; {cageDetails?.cage?.name}
            </DialogTitle>
          </DialogHeader>
          {cageDetails && (
            <div className="space-y-4">
              <div className="grid grid-cols-3 gap-3 text-sm">
                <div className="p-3 rounded-lg bg-muted/40">
                  <span className="text-xs text-muted-foreground block">Occupancy</span>
                  <strong>
                    {cageDetails.cage.current_goat_count} / {cageDetails.cage.max_capacity}
                  </strong>
                </div>
                <div className="p-3 rounded-lg bg-muted/40">
                  <span className="text-xs text-muted-foreground block">Avg Weight</span>
                  <strong>{cageDetails.cage.avg_weight_kg} kg</strong>
                </div>
                <div className="p-3 rounded-lg bg-muted/40">
                  <span className="text-xs text-muted-foreground block">Cage Expenses</span>
                  <strong>{formatINR(cageDetails.cage.total_expenses)}</strong>
                </div>
              </div>

              <div className="max-h-64 overflow-y-auto border rounded-lg">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Goat ID</TableHead>
                      <TableHead>Breed</TableHead>
                      <TableHead>Weight</TableHead>
                      <TableHead>Health</TableHead>
                      <TableHead>Sale Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {cageDetails.goats.map((g: any) => (
                      <TableRow key={g.id}>
                        <TableCell className="font-medium">{g.goat_code}</TableCell>
                        <TableCell>{g.breed}</TableCell>
                        <TableCell>{g.current_weight_kg} kg</TableCell>
                        <TableCell>{g.health_status}</TableCell>
                        <TableCell>{g.sale_status}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
