import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, Plus } from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Cage, Goat, PaginatedResponse, Season } from '@/types'

export function HealthPage() {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [statusFilter, setStatusFilter] = useState('')
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [form, setForm] = useState({
    category_id: '',
    target_scope: 'cage',
    goat_id: '',
    cage_id: '',
    season_id: '',
    medicine_name: '',
    administered_date: '',
    next_due_date: new Date().toISOString().slice(0, 10),
    dosage: '',
    vet_instructions: '',
    batch_number: '',
    cost: '0',
    administered_by: 'Farm Veterinarian',
    status: 'Scheduled',
    notes: '',
  })

  const { data: categories = [] } = useQuery<any[]>({
    queryKey: ['medical-categories'],
    queryFn: async () => (await api.get('/medical/categories')).data,
  })
  const { data: alerts } = useQuery({
    queryKey: ['medical-alerts'],
    queryFn: async () => (await api.get('/medical/alerts')).data,
  })
  const { data: recordsData } = useQuery({
    queryKey: ['medical-records', statusFilter],
    queryFn: async () => {
      const p = new URLSearchParams({ page_size: '50' })
      if (statusFilter) p.set('status', statusFilter)
      return (await api.get(`/medical/records?${p.toString()}`)).data
    },
  })
  const { data: cages = [] } = useQuery<Cage[]>({
    queryKey: ['cages'],
    queryFn: async () => (await api.get('/cages')).data,
  })
  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })
  const { data: liveGoats } = useQuery<PaginatedResponse<Goat>>({
    queryKey: ['goats-live-med'],
    queryFn: async () => (await api.get('/goats?include_sold=false&page_size=200')).data,
  })

  const createMut = useMutation({
    mutationFn: async () =>
      (
        await api.post('/medical/records', {
          category_id: Number(form.category_id),
          goat_id: form.target_scope === 'goat' && form.goat_id ? Number(form.goat_id) : null,
          cage_id: form.target_scope === 'cage' && form.cage_id ? Number(form.cage_id) : null,
          season_id: form.target_scope === 'season' && form.season_id ? Number(form.season_id) : null,
          medicine_name: form.medicine_name,
          administered_date: form.administered_date || null,
          next_due_date: form.next_due_date || null,
          dosage: form.dosage || null,
          vet_instructions: form.vet_instructions || null,
          batch_number: form.batch_number || null,
          cost: Number(form.cost || 0),
          administered_by: form.administered_by || null,
          status: form.status,
          notes: form.notes || null,
        })
      ).data,
    onSuccess: (res) => {
      setOpen(false)
      setErrorMsg(null)
      setFeedback(res.message)
      qc.invalidateQueries({ queryKey: ['medical-records'] })
      qc.invalidateQueries({ queryKey: ['medical-alerts'] })
      qc.invalidateQueries({ queryKey: ['expenses'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to save medical record.'),
  })

  const markComplete = async (id: number) => {
    await api.put(`/medical/records/${id}`, {
      status: 'Completed',
      administered_date: new Date().toISOString().slice(0, 10),
    })
    qc.invalidateQueries({ queryKey: ['medical-records'] })
    qc.invalidateQueries({ queryKey: ['medical-alerts'] })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Vaccination &amp; Veterinary Health</h1>
          <p className="text-sm text-muted-foreground">
            Configurable PPR, Deworming, Liver Tonic, ET, FMD schedules, dosages, and overdue tracking
          </p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus className="h-4 w-4" /> Add Medical / Vaccination Record
        </Button>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      {/* Alert Counters */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Card className="border-destructive/40 bg-destructive/5 cursor-pointer" onClick={() => setStatusFilter('Overdue')}>
          <CardContent className="p-4 flex items-center justify-between">
            <div>
              <div className="text-xs text-muted-foreground">Overdue Vaccinations/Doses</div>
              <div className="text-2xl font-bold text-destructive">{alerts?.counts?.overdue ?? 0}</div>
            </div>
            <AlertTriangle className="h-6 w-6 text-destructive" />
          </CardContent>
        </Card>
        <Card className="border-amber-500/40 bg-amber-500/5">
          <CardContent className="p-4">
            <div className="text-xs text-muted-foreground">Due Today</div>
            <div className="text-2xl font-bold text-amber-600">{alerts?.counts?.due_today ?? 0}</div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <div className="text-xs text-muted-foreground">Upcoming (Next 7 Days)</div>
            <div className="text-2xl font-bold">{alerts?.counts?.upcoming_7_days ?? 0}</div>
          </CardContent>
        </Card>
        <Card className="cursor-pointer" onClick={() => setStatusFilter('Pending Treatment')}>
          <CardContent className="p-4">
            <div className="text-xs text-muted-foreground">Pending Medical Treatments</div>
            <div className="text-2xl font-bold">{alerts?.counts?.pending_treatments ?? 0}</div>
          </CardContent>
        </Card>
      </div>

      <div className="flex items-center gap-3">
        <SelectField value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-56">
          <option value="">All Statuses</option>
          <option value="Scheduled">Scheduled</option>
          <option value="Overdue">Overdue</option>
          <option value="Pending Treatment">Pending Treatment</option>
          <option value="Completed">Completed</option>
        </SelectField>
      </div>

      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Record</TableHead>
                <TableHead>Goat / Cage</TableHead>
                <TableHead>Category &amp; Medicine</TableHead>
                <TableHead>Dosage</TableHead>
                <TableHead>Due / Administered</TableHead>
                <TableHead>Cost</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {(recordsData?.items || []).map((r: any) => (
                <TableRow key={r.id}>
                  <TableCell className="font-mono text-xs">{r.record_code}</TableCell>
                  <TableCell>
                    <div className="font-medium">{r.goat_code || 'Group'}</div>
                    <div className="text-xs text-muted-foreground">{r.cage_number || r.season_name || '-'}</div>
                  </TableCell>
                  <TableCell>
                    <div className="font-medium">{r.medicine_name}</div>
                    <div className="text-xs text-muted-foreground">{r.medical_category_name}</div>
                  </TableCell>
                  <TableCell className="text-xs">{r.dosage || 'As prescribed'}</TableCell>
                  <TableCell className="text-xs">
                    <div>Due: {r.next_due_date || '-'}</div>
                    <div className="text-muted-foreground">Done: {r.administered_date || '-'}</div>
                  </TableCell>
                  <TableCell>{formatINR(r.cost)}</TableCell>
                  <TableCell>
                    <Badge
                      variant={
                        r.status === 'Completed'
                          ? 'success'
                          : r.status === 'Overdue'
                            ? 'destructive'
                            : 'warning'
                      }
                    >
                      {r.status}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    {r.status !== 'Completed' && (
                      <Button variant="ghost" size="sm" onClick={() => markComplete(r.id)}>
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" /> Complete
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
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Schedule / Record Vaccination or Treatment</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <Label>Medical Category</Label>
              <SelectField value={form.category_id} onChange={(e) => setForm({ ...form, category_id: e.target.value })}>
                <option value="">Select category...</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Apply To</Label>
              <SelectField value={form.target_scope} onChange={(e) => setForm({ ...form, target_scope: e.target.value })}>
                <option value="cage">Entire Cage</option>
                <option value="goat">Single Goat</option>
                <option value="season">Entire Season</option>
              </SelectField>
            </div>
            {form.target_scope === 'cage' && (
              <div>
                <Label>Cage</Label>
                <SelectField value={form.cage_id} onChange={(e) => setForm({ ...form, cage_id: e.target.value })}>
                  <option value="">Select cage...</option>
                  {cages.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.cage_number} ({c.current_goat_count} goats)
                    </option>
                  ))}
                </SelectField>
              </div>
            )}
            {form.target_scope === 'goat' && (
              <div>
                <Label>Goat</Label>
                <SelectField value={form.goat_id} onChange={(e) => setForm({ ...form, goat_id: e.target.value })}>
                  <option value="">Select goat...</option>
                  {(liveGoats?.items || []).map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.goat_code} - {g.breed}
                    </option>
                  ))}
                </SelectField>
              </div>
            )}
            {form.target_scope === 'season' && (
              <div>
                <Label>Season</Label>
                <SelectField value={form.season_id} onChange={(e) => setForm({ ...form, season_id: e.target.value })}>
                  <option value="">Select season...</option>
                  {seasons.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </SelectField>
              </div>
            )}
            <div>
              <Label>Medicine / Vaccine Name</Label>
              <Input value={form.medicine_name} onChange={(e) => setForm({ ...form, medicine_name: e.target.value })} placeholder="Raksha PPR / Albendazole" />
            </div>
            <div>
              <Label>Dosage (Vet Prescribed)</Label>
              <Input value={form.dosage} onChange={(e) => setForm({ ...form, dosage: e.target.value })} placeholder="1 ml SC" />
            </div>
            <div>
              <Label>Next Due Date</Label>
              <Input type="date" value={form.next_due_date} onChange={(e) => setForm({ ...form, next_due_date: e.target.value })} />
            </div>
            <div>
              <Label>Administered Date (if completed)</Label>
              <Input type="date" value={form.administered_date} onChange={(e) => setForm({ ...form, administered_date: e.target.value })} />
            </div>
            <div>
              <Label>Status</Label>
              <SelectField value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                <option value="Scheduled">Scheduled</option>
                <option value="Completed">Completed</option>
                <option value="Pending Treatment">Pending Treatment</option>
              </SelectField>
            </div>
            <div>
              <Label>Total Cost (INR)</Label>
              <Input type="number" value={form.cost} onChange={(e) => setForm({ ...form, cost: e.target.value })} />
            </div>
            <div>
              <Label>Batch Number</Label>
              <Input value={form.batch_number} onChange={(e) => setForm({ ...form, batch_number: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <Label>Veterinary Instructions / Notes</Label>
              <Textarea value={form.vet_instructions} onChange={(e) => setForm({ ...form, vet_instructions: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMut.mutate()} disabled={createMut.isPending}>
              Save Medical Schedule
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
