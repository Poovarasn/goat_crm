import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Plus, Scale } from 'lucide-react'
import api from '@/services/api/client'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Goat, PaginatedResponse } from '@/types'

export function WeightsPage() {
  const qc = useQueryClient()
  const [singleOpen, setSingleOpen] = useState(false)
  const [bulkOpen, setBulkOpen] = useState(false)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [singleForm, setSingleForm] = useState({
    goat_id: '',
    measurement_date: new Date().toISOString().slice(0, 10),
    current_weight_kg: '',
    target_weight_kg: '',
    notes: '',
  })

  const [bulkDate, setBulkDate] = useState(new Date().toISOString().slice(0, 10))
  const [bulkLines, setBulkLines] = useState('')

  const { data: weightsData } = useQuery({
    queryKey: ['weights'],
    queryFn: async () => (await api.get('/weights?page_size=50')).data,
  })
  const { data: chartData } = useQuery({
    queryKey: ['weight-charts'],
    queryFn: async () => (await api.get('/weights/charts')).data,
  })
  const { data: liveGoats } = useQuery<PaginatedResponse<Goat>>({
    queryKey: ['goats-live-weights'],
    queryFn: async () => (await api.get('/goats?include_sold=false&page_size=200')).data,
  })

  const singleMut = useMutation({
    mutationFn: async () =>
      (
        await api.post('/weights', {
          goat_id: Number(singleForm.goat_id),
          measurement_date: singleForm.measurement_date,
          current_weight_kg: Number(singleForm.current_weight_kg),
          target_weight_kg: singleForm.target_weight_kg ? Number(singleForm.target_weight_kg) : null,
          notes: singleForm.notes || null,
        })
      ).data,
    onSuccess: (res) => {
      setSingleOpen(false)
      setErrorMsg(null)
      setFeedback(`Recorded ${res.current_weight_kg} kg for ${res.goat_code}. Remaining: ${res.remaining_weight_kg} kg.`)
      qc.invalidateQueries({ queryKey: ['weights'] })
      qc.invalidateQueries({ queryKey: ['weight-charts'] })
      qc.invalidateQueries({ queryKey: ['goats'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to record weight.'),
  })

  const bulkMut = useMutation({
    mutationFn: async () => {
      const codeMap = new Map((liveGoats?.items || []).map((g) => [g.goat_code.toUpperCase(), g.id]))
      const items = bulkLines
        .split('\n')
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const [code, wt] = line.split(/[,\s]+/)
          const gid = codeMap.get((code || '').toUpperCase())
          if (!gid) throw new Error(`Goat ID "${code}" not found among live goats.`)
          return { goat_id: gid, current_weight_kg: Number(wt) }
        })
      if (items.length === 0) throw new Error('Enter at least one line (e.g. SG0016, 24.5)')
      return (await api.post('/weights/bulk', { measurement_date: bulkDate, items })).data
    },
    onSuccess: (res) => {
      setBulkOpen(false)
      setErrorMsg(null)
      setFeedback(res.message)
      setBulkLines('')
      qc.invalidateQueries({ queryKey: ['weights'] })
      qc.invalidateQueries({ queryKey: ['weight-charts'] })
      qc.invalidateQueries({ queryKey: ['goats'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || err.message || 'Bulk entry failed.'),
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Weight &amp; Growth Management</h1>
          <p className="text-sm text-muted-foreground">
            Track ADG, remaining weight to target, estimated maturity date, and Ready-for-Sale status
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setBulkOpen(true)}>
            <Scale className="h-4 w-4" /> Bulk Weight Entry
          </Button>
          <Button onClick={() => setSingleOpen(true)}>
            <Plus className="h-4 w-4" /> Record Weight
          </Button>
        </div>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Flock Weight Growth Trend</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData?.trend || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="date" fontSize={11} />
                <YAxis fontSize={12} />
                <Tooltip />
                <Line type="monotone" dataKey="avg_weight_kg" stroke="#15803d" strokeWidth={2.5} name="Avg Weight (kg)" />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Cage-wise Average Weight (kg)</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData?.cage_weights || []}>
                <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
                <XAxis dataKey="cage_number" fontSize={12} />
                <YAxis fontSize={12} />
                <Tooltip />
                <Bar dataKey="avg_weight_kg" fill="#0284c7" radius={[4, 4, 0, 0]} name="Avg Weight (kg)" />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Recent Weight Measurements</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Date</TableHead>
                <TableHead>Goat ID</TableHead>
                <TableHead>Prev &rarr; Current</TableHead>
                <TableHead>Gain / Days</TableHead>
                <TableHead>ADG / Monthly</TableHead>
                <TableHead>Target / Remaining</TableHead>
                <TableHead>Est. Maturity</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(weightsData?.items || []).map((w: any) => (
                <TableRow key={w.id}>
                  <TableCell>{w.measurement_date}</TableCell>
                  <TableCell className="font-semibold">{w.goat_code}</TableCell>
                  <TableCell>
                    {w.previous_weight_kg} &rarr; <strong>{w.current_weight_kg} kg</strong>
                  </TableCell>
                  <TableCell>
                    <Badge variant={w.weight_gained_kg >= 0 ? 'success' : 'destructive'}>
                      {w.weight_gained_kg >= 0 ? `+${w.weight_gained_kg}` : w.weight_gained_kg} kg
                    </Badge>{' '}
                    <span className="text-xs text-muted-foreground">({w.days_since_previous}d)</span>
                  </TableCell>
                  <TableCell className="text-xs">
                    {w.average_daily_gain_kg} kg/d &bull; {w.monthly_weight_gain_kg} kg/mo
                  </TableCell>
                  <TableCell>
                    {w.target_weight_kg} kg /{' '}
                    <span className={w.remaining_weight_kg === 0 ? 'text-emerald-600 font-semibold' : ''}>
                      {w.remaining_weight_kg === 0 ? 'Target Reached' : `${w.remaining_weight_kg} kg left`}
                    </span>
                  </TableCell>
                  <TableCell className="text-xs">{w.estimated_maturity_date || '-'}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Single Weight Dialog */}
      <Dialog open={singleOpen} onOpenChange={setSingleOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Record Goat Weight</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Goat</Label>
              <SelectField value={singleForm.goat_id} onChange={(e) => setSingleForm({ ...singleForm, goat_id: e.target.value })}>
                <option value="">Select goat...</option>
                {(liveGoats?.items || []).map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.goat_code} - {g.breed} ({g.current_weight_kg} kg)
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Measurement Date</Label>
              <Input type="date" value={singleForm.measurement_date} onChange={(e) => setSingleForm({ ...singleForm, measurement_date: e.target.value })} />
            </div>
            <div>
              <Label>Current Weight (kg)</Label>
              <Input type="number" step="0.1" value={singleForm.current_weight_kg} onChange={(e) => setSingleForm({ ...singleForm, current_weight_kg: e.target.value })} />
            </div>
            <div>
              <Label>Target Weight Override (optional kg)</Label>
              <Input type="number" step="0.1" value={singleForm.target_weight_kg} onChange={(e) => setSingleForm({ ...singleForm, target_weight_kg: e.target.value })} />
            </div>
            <div>
              <Label>Notes</Label>
              <Textarea value={singleForm.notes} onChange={(e) => setSingleForm({ ...singleForm, notes: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setSingleOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => singleMut.mutate()} disabled={singleMut.isPending}>
              Save Measurement
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Bulk Weight Dialog */}
      <Dialog open={bulkOpen} onOpenChange={setBulkOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Bulk Weight Entry</DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Measurement Date</Label>
              <Input type="date" value={bulkDate} onChange={(e) => setBulkDate(e.target.value)} />
            </div>
            <div>
              <Label>Entries (one per line: GOAT_CODE, WEIGHT_KG)</Label>
              <Textarea
                rows={6}
                value={bulkLines}
                onChange={(e) => setBulkLines(e.target.value)}
                placeholder={'SG0016, 25.4\nSG0017, 23.8'}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setBulkOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => bulkMut.mutate()} disabled={bulkMut.isPending}>
              Save All Weights
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
