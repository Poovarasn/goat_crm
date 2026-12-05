import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Season } from '@/types'

export function SeasonsPage() {
  const qc = useQueryClient()
  const [seasonOpen, setSeasonOpen] = useState(false)
  const [batchOpen, setBatchOpen] = useState(false)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [sForm, setSForm] = useState({
    name: '',
    start_date: new Date().toISOString().slice(0, 10),
    expected_sale_date: '',
    starting_avg_weight_kg: '12',
    target_weight_kg: '25',
    status: 'Growing',
    notes: '',
  })

  const [bForm, setBForm] = useState({
    season_id: '',
    name: '',
    start_date: new Date().toISOString().slice(0, 10),
    target_weight_kg: '25',
    expected_sale_date: '',
    notes: '',
  })

  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })
  const { data: batches = [] } = useQuery<any[]>({
    queryKey: ['batches'],
    queryFn: async () => (await api.get('/batches')).data,
  })

  const createSeason = useMutation({
    mutationFn: async () =>
      (
        await api.post('/seasons', {
          name: sForm.name,
          start_date: sForm.start_date,
          expected_sale_date: sForm.expected_sale_date || null,
          starting_avg_weight_kg: Number(sForm.starting_avg_weight_kg),
          target_weight_kg: Number(sForm.target_weight_kg),
          status: sForm.status,
          notes: sForm.notes || null,
        })
      ).data,
    onSuccess: () => {
      setSeasonOpen(false)
      setErrorMsg(null)
      setFeedback('Season created.')
      qc.invalidateQueries({ queryKey: ['seasons'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to create season.'),
  })

  const createBatch = useMutation({
    mutationFn: async () =>
      (
        await api.post('/batches', {
          season_id: Number(bForm.season_id),
          name: bForm.name,
          start_date: bForm.start_date,
          target_weight_kg: Number(bForm.target_weight_kg),
          expected_sale_date: bForm.expected_sale_date || null,
          notes: bForm.notes || null,
        })
      ).data,
    onSuccess: () => {
      setBatchOpen(false)
      setErrorMsg(null)
      setFeedback('Batch created.')
      qc.invalidateQueries({ queryKey: ['batches'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to create batch.'),
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Seasons &amp; Batches</h1>
          <p className="text-sm text-muted-foreground">
            Track separate purchases, expenses, growth targets, and P&amp;L per farming season
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setBatchOpen(true)}>
            <Plus className="h-4 w-4" /> Add Batch
          </Button>
          <Button onClick={() => setSeasonOpen(true)}>
            <Plus className="h-4 w-4" /> Add Season
          </Button>
        </div>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {seasons.map((s) => (
          <Card key={s.id}>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle>{s.name}</CardTitle>
                <Badge>{s.status}</Badge>
              </div>
              <div className="text-xs text-muted-foreground">
                Code: {s.code} &bull; Start: {s.start_date} &bull; Expected Sale: {s.expected_sale_date || 'Configurable'}
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-4 gap-2 text-xs bg-muted/40 rounded-lg p-3">
                <div>
                  <span className="text-muted-foreground block">Total Goats</span>
                  <strong className="text-sm">{s.goat_count}</strong>
                </div>
                <div>
                  <span className="text-muted-foreground block">Live / Ready</span>
                  <strong className="text-sm">
                    {s.live_count} / {s.ready_count}
                  </strong>
                </div>
                <div>
                  <span className="text-muted-foreground block">Avg Weight</span>
                  <strong className="text-sm">{s.avg_current_weight_kg} kg</strong>
                </div>
                <div>
                  <span className="text-muted-foreground block">Target</span>
                  <strong className="text-sm">{s.target_weight_kg} kg</strong>
                </div>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                <div>
                  <span className="text-muted-foreground block">Purchases</span>
                  <strong>{formatINR(s.total_purchase_investment)}</strong>
                </div>
                <div>
                  <span className="text-muted-foreground block">Op. Expenses</span>
                  <strong>{formatINR(s.total_expenses)}</strong>
                </div>
                <div>
                  <span className="text-muted-foreground block">Sales Revenue</span>
                  <strong className="text-emerald-600">{formatINR(s.total_sales_revenue)}</strong>
                </div>
                <div>
                  <span className="text-muted-foreground block">Season Net P&amp;L</span>
                  <strong className={s.net_profit >= 0 ? 'text-emerald-600' : 'text-destructive'}>
                    {formatINR(s.net_profit)}
                  </strong>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Batches</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Code</TableHead>
                <TableHead>Batch Name</TableHead>
                <TableHead>Season</TableHead>
                <TableHead>Start Date</TableHead>
                <TableHead>Target Weight</TableHead>
                <TableHead>Goats</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {batches.map((b) => (
                <TableRow key={b.id}>
                  <TableCell className="font-mono text-xs">{b.code}</TableCell>
                  <TableCell className="font-medium">{b.name}</TableCell>
                  <TableCell>{b.season_name}</TableCell>
                  <TableCell>{b.start_date}</TableCell>
                  <TableCell>{b.target_weight_kg} kg</TableCell>
                  <TableCell>{b.goat_count}</TableCell>
                  <TableCell>
                    <Badge variant="outline">{b.status}</Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Season Modal */}
      <Dialog open={seasonOpen} onOpenChange={setSeasonOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Create Farming Season</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Season Name</Label>
              <Input value={sForm.name} onChange={(e) => setSForm({ ...sForm, name: e.target.value })} placeholder="Season 3 - Summer 2027" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Start Date</Label>
                <Input type="date" value={sForm.start_date} onChange={(e) => setSForm({ ...sForm, start_date: e.target.value })} />
              </div>
              <div>
                <Label>Expected Sale Date</Label>
                <Input type="date" value={sForm.expected_sale_date} onChange={(e) => setSForm({ ...sForm, expected_sale_date: e.target.value })} />
              </div>
              <div>
                <Label>Starting Avg Weight (kg)</Label>
                <Input type="number" step="0.1" value={sForm.starting_avg_weight_kg} onChange={(e) => setSForm({ ...sForm, starting_avg_weight_kg: e.target.value })} />
              </div>
              <div>
                <Label>Target Weight (kg)</Label>
                <Input type="number" step="0.1" value={sForm.target_weight_kg} onChange={(e) => setSForm({ ...sForm, target_weight_kg: e.target.value })} />
              </div>
            </div>
            <div>
              <Label>Status</Label>
              <SelectField value={sForm.status} onChange={(e) => setSForm({ ...sForm, status: e.target.value })}>
                <option value="Planning">Planning</option>
                <option value="Growing">Growing</option>
                <option value="Ready">Ready</option>
                <option value="Completed">Completed</option>
              </SelectField>
            </div>
            <div>
              <Label>Notes</Label>
              <Textarea value={sForm.notes} onChange={(e) => setSForm({ ...sForm, notes: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setSeasonOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createSeason.mutate()} disabled={createSeason.isPending}>
              Save Season
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Batch Modal */}
      <Dialog open={batchOpen} onOpenChange={setBatchOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Create Batch</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Season</Label>
              <SelectField value={bForm.season_id} onChange={(e) => setBForm({ ...bForm, season_id: e.target.value })}>
                <option value="">Select season...</option>
                {seasons.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Batch Name</Label>
              <Input value={bForm.name} onChange={(e) => setBForm({ ...bForm, name: e.target.value })} placeholder="Batch 3A" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label>Start Date</Label>
                <Input type="date" value={bForm.start_date} onChange={(e) => setBForm({ ...bForm, start_date: e.target.value })} />
              </div>
              <div>
                <Label>Target Weight (kg)</Label>
                <Input type="number" step="0.1" value={bForm.target_weight_kg} onChange={(e) => setBForm({ ...bForm, target_weight_kg: e.target.value })} />
              </div>
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setBatchOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createBatch.mutate()} disabled={createBatch.isPending}>
              Save Batch
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
