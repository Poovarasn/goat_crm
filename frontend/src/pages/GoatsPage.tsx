import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Camera, Download, Eye, Plus, QrCode, Search, Trash2, Upload } from 'lucide-react'
import { Html5QrcodeScanner } from 'html5-qrcode'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ConfirmDialog } from '@/components/ui/confirm-dialog'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label, SelectField, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Cage, Goat, PaginatedResponse, Season } from '@/types'

export function GoatsPage() {
  const qc = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [seasonFilter, setSeasonFilter] = useState('')
  const [cageFilter, setCageFilter] = useState('')
  const [saleFilter, setSaleFilter] = useState('')
  const [addOpen, setAddOpen] = useState(false)
  const [scannerOpen, setScannerOpen] = useState(false)
  const [selectedGoatId, setSelectedGoatId] = useState<number | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Goat | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [form, setForm] = useState({
    goat_code: '',
    name: '',
    breed: 'Boer Cross',
    gender: 'Male',
    age_group: 'Kid',
    initial_weight_kg: '12',
    target_weight_kg: '25',
    purchase_price: '5000',
    current_cage_id: '',
    season_id: '',
    override_capacity: false,
    notes: '',
  })

  const { data: seasons = [] } = useQuery<Season[]>({
    queryKey: ['seasons'],
    queryFn: async () => (await api.get('/seasons')).data,
  })
  const { data: cages = [] } = useQuery<Cage[]>({
    queryKey: ['cages'],
    queryFn: async () => (await api.get('/cages')).data,
  })

  const { data, isLoading } = useQuery<PaginatedResponse<Goat>>({
    queryKey: ['goats', page, search, seasonFilter, cageFilter, saleFilter],
    queryFn: async () => {
      const p = new URLSearchParams({ page: String(page), page_size: '20' })
      if (search) p.set('search', search)
      if (seasonFilter) p.set('season_id', seasonFilter)
      if (cageFilter) p.set('cage_id', cageFilter)
      if (saleFilter) p.set('sale_status', saleFilter)
      return (await api.get(`/goats?${p.toString()}`)).data
    },
  })

  const { data: profileData } = useQuery({
    queryKey: ['goat-profile', selectedGoatId],
    queryFn: async () => (await api.get(`/goats/${selectedGoatId}`)).data,
    enabled: selectedGoatId !== null,
  })

  // Handle ?lookup=CODE from top bar QR scan
  useEffect(() => {
    const code = searchParams.get('lookup')
    if (code) {
      api
        .get(`/goats/lookup/${encodeURIComponent(code)}`)
        .then((res) => {
          setSelectedGoatId(res.data.goat.id)
          setSearchParams({})
        })
        .catch(() => {
          setErrorMsg(`No goat found matching code "${code}".`)
          setSearchParams({})
        })
    }
  }, [searchParams, setSearchParams])

  // Camera QR Scanner lifecycle
  useEffect(() => {
    if (!scannerOpen) return
    const timer = setTimeout(() => {
      const scanner = new Html5QrcodeScanner('qr-reader', { fps: 10, qrbox: 220 }, false)
      scanner.render(
        (decodedText) => {
          scanner.clear().catch(() => {})
          setScannerOpen(false)
          api
            .get(`/goats/lookup/${encodeURIComponent(decodedText)}`)
            .then((res) => setSelectedGoatId(res.data.goat.id))
            .catch(() => setErrorMsg(`No goat matched QR "${decodedText}"`))
        },
        () => {}
      )
      return () => scanner.clear().catch(() => {})
    }, 150)
    return () => clearTimeout(timer)
  }, [scannerOpen])

  const createMut = useMutation({
    mutationFn: async () => {
      return (
        await api.post('/goats', {
          goat_code: form.goat_code || null,
          name: form.name || null,
          breed: form.breed,
          gender: form.gender,
          age_group: form.age_group,
          initial_weight_kg: Number(form.initial_weight_kg),
          target_weight_kg: Number(form.target_weight_kg),
          purchase_price: Number(form.purchase_price),
          current_cage_id: form.current_cage_id ? Number(form.current_cage_id) : null,
          season_id: form.season_id ? Number(form.season_id) : null,
          override_capacity: form.override_capacity,
          notes: form.notes || null,
        })
      ).data
    },
    onSuccess: (created) => {
      setAddOpen(false)
      setFeedback(`Registered goat ${created.goat_code} with QR code.`)
      setErrorMsg(null)
      qc.invalidateQueries({ queryKey: ['goats'] })
      qc.invalidateQueries({ queryKey: ['cages'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to register goat.'),
  })

  const deleteMut = useMutation({
    mutationFn: async (id: number) => (await api.delete(`/goats/${id}`)).data,
    onSuccess: () => {
      setDeleteTarget(null)
      setFeedback('Goat record deleted.')
      qc.invalidateQueries({ queryKey: ['goats'] })
    },
    onError: (err: any) => {
      setDeleteTarget(null)
      setErrorMsg(err.response?.data?.detail || 'Unable to delete goat.')
    },
  })

  const handleExcelImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    try {
      const res = await api.post('/goats/import-excel', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      setFeedback(res.data.message)
      setErrorMsg(null)
      qc.invalidateQueries({ queryKey: ['goats'] })
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Excel import failed.')
    }
    e.target.value = ''
  }

  const handleExcelExport = async () => {
    const res = await api.get('/goats/export-excel', { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = 'goats_export.xlsx'
    a.click()
    URL.revokeObjectURL(url)
  }

  const handlePhotoUpload = async (goatId: number, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    await api.post(`/goats/${goatId}/photo`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    qc.invalidateQueries({ queryKey: ['goat-profile', goatId] })
    qc.invalidateQueries({ queryKey: ['goats'] })
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Goat Management</h1>
          <p className="text-sm text-muted-foreground">
            Individual profiles, QR identification, health status, and bulk Excel operations
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => setScannerOpen(true)}>
            <Camera className="h-4 w-4" /> Scan QR
          </Button>
          <label className="inline-flex">
            <input type="file" accept=".xlsx" className="hidden" onChange={handleExcelImport} />
            <span className="inline-flex items-center gap-1.5 h-8 px-3 rounded-md border bg-card text-xs font-medium cursor-pointer hover:bg-accent">
              <Upload className="h-3.5 w-3.5" /> Import Excel
            </span>
          </label>
          <Button variant="outline" size="sm" onClick={handleExcelExport}>
            <Download className="h-4 w-4" /> Export Excel
          </Button>
          <Button size="sm" onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" /> Register Goat
          </Button>
        </div>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      {/* Filters */}
      <Card>
        <CardContent className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative lg:col-span-2">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-muted-foreground" />
            <Input
              placeholder="Search Goat ID, name, breed..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              className="pl-9"
            />
          </div>
          <SelectField
            value={seasonFilter}
            onChange={(e) => {
              setSeasonFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Seasons</option>
            {seasons.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            value={cageFilter}
            onChange={(e) => {
              setCageFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Cages</option>
            {cages.map((c) => (
              <option key={c.id} value={c.id}>
                {c.cage_number} ({c.name})
              </option>
            ))}
          </SelectField>
          <SelectField
            value={saleFilter}
            onChange={(e) => {
              setSaleFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Sale Statuses</option>
            <option value="Available">Available</option>
            <option value="Ready for Sale">Ready for Sale</option>
            <option value="Sold">Sold</option>
          </SelectField>
        </CardContent>
      </Card>

      {/* Table */}
      <Card>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Goat ID</TableHead>
                <TableHead>Breed / Gender</TableHead>
                <TableHead>Cage &amp; Season</TableHead>
                <TableHead>Weight (Cur / Target)</TableHead>
                <TableHead>Health</TableHead>
                <TableHead>Sale Status</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading ? (
                <TableRow>
                  <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">
                    Loading goats...
                  </TableCell>
                </TableRow>
              ) : (data?.items || []).length === 0 ? (
                <TableRow>
                  <TableCell colSpan={7} className="text-center py-8 text-muted-foreground">
                    No goats matched your filters.
                  </TableCell>
                </TableRow>
              ) : (
                data?.items.map((g) => (
                  <TableRow key={g.id}>
                    <TableCell>
                      <div className="font-semibold">{g.goat_code}</div>
                      <div className="text-xs text-muted-foreground">{g.name}</div>
                    </TableCell>
                    <TableCell>
                      <div>{g.breed}</div>
                      <div className="text-xs text-muted-foreground">
                        {g.gender} &bull; {g.age_group}
                      </div>
                    </TableCell>
                    <TableCell>
                      <div>{g.cage_number || 'Unassigned'}</div>
                      <div className="text-xs text-muted-foreground">{g.season_name || '-'}</div>
                    </TableCell>
                    <TableCell>
                      <span className="font-medium">{g.current_weight_kg} kg</span>
                      <span className="text-xs text-muted-foreground"> / {g.target_weight_kg} kg</span>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          g.health_status === 'Healthy'
                            ? 'success'
                            : g.health_status === 'Deceased'
                              ? 'destructive'
                              : 'warning'
                        }
                      >
                        {g.health_status}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          g.sale_status === 'Ready for Sale'
                            ? 'success'
                            : g.sale_status === 'Sold'
                              ? 'secondary'
                              : 'outline'
                        }
                      >
                        {g.sale_status}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right space-x-1">
                      <Button variant="ghost" size="sm" onClick={() => setSelectedGoatId(g.id)}>
                        <Eye className="h-4 w-4" /> Profile
                      </Button>
                      <Button variant="ghost" size="icon" onClick={() => setDeleteTarget(g)}>
                        <Trash2 className="h-4 w-4 text-destructive" />
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Pagination */}
      {data && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <div>
            Showing page {data.page} of {data.total_pages} ({data.total} total goats)
          </div>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= data.total_pages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}

      {/* Register Goat Modal */}
      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Register New Goat</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <Label>Goat ID (leave blank for auto)</Label>
              <Input value={form.goat_code} onChange={(e) => setForm({ ...form, goat_code: e.target.value })} placeholder="G0201" />
            </div>
            <div>
              <Label>Name / Identification</Label>
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Boer Buck #1" />
            </div>
            <div>
              <Label>Breed</Label>
              <Input value={form.breed} onChange={(e) => setForm({ ...form, breed: e.target.value })} />
            </div>
            <div>
              <Label>Gender</Label>
              <SelectField value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}>
                <option value="Male">Male</option>
                <option value="Female">Female</option>
              </SelectField>
            </div>
            <div>
              <Label>Age Group</Label>
              <SelectField value={form.age_group} onChange={(e) => setForm({ ...form, age_group: e.target.value })}>
                <option value="Kid">Kid</option>
                <option value="Mature">Mature</option>
              </SelectField>
            </div>
            <div>
              <Label>Initial Weight (kg)</Label>
              <Input type="number" step="0.1" value={form.initial_weight_kg} onChange={(e) => setForm({ ...form, initial_weight_kg: e.target.value })} />
            </div>
            <div>
              <Label>Target Weight (kg)</Label>
              <Input type="number" step="0.1" value={form.target_weight_kg} onChange={(e) => setForm({ ...form, target_weight_kg: e.target.value })} />
            </div>
            <div>
              <Label>Purchase Price (INR)</Label>
              <Input type="number" value={form.purchase_price} onChange={(e) => setForm({ ...form, purchase_price: e.target.value })} />
            </div>
            <div>
              <Label>Cage</Label>
              <SelectField value={form.current_cage_id} onChange={(e) => setForm({ ...form, current_cage_id: e.target.value })}>
                <option value="">Unassigned</option>
                {cages.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.cage_number} ({c.current_goat_count}/{c.max_capacity})
                  </option>
                ))}
              </SelectField>
            </div>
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
            <div className="sm:col-span-2">
              <Label>Notes</Label>
              <Textarea value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMut.mutate()} disabled={createMut.isPending}>
              {createMut.isPending ? 'Saving...' : 'Save Goat'}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Goat Profile Modal */}
      <Dialog open={selectedGoatId !== null} onOpenChange={(o) => !o && setSelectedGoatId(null)}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              Goat Profile: {profileData?.goat?.goat_code} ({profileData?.goat?.breed})
            </DialogTitle>
          </DialogHeader>
          {profileData && (
            <div className="space-y-4">
              <div className="flex flex-col sm:flex-row gap-4 items-start border rounded-lg p-4 bg-muted/20">
                <div className="flex flex-col items-center gap-2">
                  {profileData.goat.qr_image_path ? (
                    <img src={profileData.goat.qr_image_path} alt="QR" className="w-28 h-28 border rounded bg-white p-1" />
                  ) : (
                    <QrCode className="w-24 h-24 text-muted-foreground" />
                  )}
                  <span className="text-[11px] font-mono text-muted-foreground">{profileData.goat.qr_code_value}</span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-6 gap-y-2 text-sm flex-1">
                  <div>
                    <span className="text-muted-foreground text-xs block">Gender / Age</span>
                    <strong>
                      {profileData.goat.gender} &bull; {profileData.goat.age_group}
                    </strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground text-xs block">Current / Target Weight</span>
                    <strong>
                      {profileData.goat.current_weight_kg} kg / {profileData.goat.target_weight_kg} kg
                    </strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground text-xs block">Cage / Season</span>
                    <strong>
                      {profileData.goat.cage_number || '-'} / {profileData.goat.season_name || '-'}
                    </strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground text-xs block">Purchase Price</span>
                    <strong>{formatINR(profileData.goat.purchase_price)}</strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground text-xs block">Estimated Value</span>
                    <strong>{formatINR(profileData.goat.estimated_value)}</strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground text-xs block">Vaccination / Deworming</span>
                    <strong>
                      {profileData.goat.vaccination_status} / {profileData.goat.deworming_status}
                    </strong>
                  </div>
                  <div className="col-span-2 sm:col-span-3 pt-1 flex items-center gap-3">
                    {profileData.goat.primary_photo_path && (
                      <img src={profileData.goat.primary_photo_path} alt="Goat" className="h-14 w-14 rounded object-cover border" />
                    )}
                    <label className="inline-flex items-center gap-1 text-xs text-primary cursor-pointer hover:underline">
                      <Upload className="h-3.5 w-3.5" /> Upload Goat Photo
                      <input type="file" accept="image/*" className="hidden" onChange={(e) => handlePhotoUpload(profileData.goat.id, e)} />
                    </label>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card>
                  <CardHeader className="py-3">
                    <CardTitle className="text-sm">Weight History ({profileData.weights.length})</CardTitle>
                  </CardHeader>
                  <CardContent className="p-0 max-h-48 overflow-y-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Date</TableHead>
                          <TableHead>Weight</TableHead>
                          <TableHead>ADG</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {profileData.weights.map((w: any) => (
                          <TableRow key={w.id}>
                            <TableCell className="text-xs">{w.measurement_date}</TableCell>
                            <TableCell className="text-xs font-medium">{w.current_weight_kg} kg</TableCell>
                            <TableCell className="text-xs">{w.average_daily_gain_kg} kg/d</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="py-3">
                    <CardTitle className="text-sm">Medical History ({profileData.medical_history.length})</CardTitle>
                  </CardHeader>
                  <CardContent className="p-0 max-h-48 overflow-y-auto">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Medicine</TableHead>
                          <TableHead>Due</TableHead>
                          <TableHead>Status</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {profileData.medical_history.map((m: any) => (
                          <TableRow key={m.id}>
                            <TableCell className="text-xs">{m.medicine_name}</TableCell>
                            <TableCell className="text-xs">{m.next_due_date || m.administered_date || '-'}</TableCell>
                            <TableCell className="text-xs">{m.status}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </CardContent>
                </Card>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* QR Scanner Modal */}
      <Dialog open={scannerOpen} onOpenChange={setScannerOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Scan Goat QR Code</DialogTitle>
          </DialogHeader>
          <div id="qr-reader" className="w-full" />
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={deleteTarget !== null}
        onOpenChange={(o) => !o && setDeleteTarget(null)}
        title={`Delete Goat ${deleteTarget?.goat_code}?`}
        description="This permanently removes the goat profile and its weight history."
        confirmLabel="Delete Goat"
        loading={deleteMut.isPending}
        onConfirm={() => deleteTarget && deleteMut.mutate(deleteTarget.id)}
      />
    </div>
  )
}
