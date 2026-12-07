import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Baby, Camera, Download, Eye, HeartHandshake, Plus, QrCode, Search, Trash2, Upload } from 'lucide-react'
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import type { BreedingFemaleMonitor, BreedingMonitorResponse, Cage, Goat, PaginatedResponse, Season } from '@/types'

export function GoatsPage() {
  const qc = useQueryClient()
  const [searchParams, setSearchParams] = useSearchParams()
  const [activeTab, setActiveTab] = useState<'registry' | 'breeding'>('registry')
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [speciesFilter, setSpeciesFilter] = useState('')
  const [purposeFilter, setPurposeFilter] = useState('')
  const [seasonFilter, setSeasonFilter] = useState('')
  const [cageFilter, setCageFilter] = useState('')
  const [saleFilter, setSaleFilter] = useState('')
  const [breedingStatusFilter, setBreedingStatusFilter] = useState('')
  const [addOpen, setAddOpen] = useState(false)
  const [scannerOpen, setScannerOpen] = useState(false)
  const [selectedGoatId, setSelectedGoatId] = useState<number | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Goat | null>(null)
  const [matingTarget, setMatingTarget] = useState<BreedingFemaleMonitor | null>(null)
  const [deliveryTarget, setDeliveryTarget] = useState<BreedingFemaleMonitor | null>(null)
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const [form, setForm] = useState({
    goat_code: '',
    name: '',
    species: 'Goat',
    breed: 'Boer Cross',
    gender: 'Male',
    purpose: 'Sale',
    age_group: 'Kid',
    initial_weight_kg: '12',
    target_weight_kg: '25',
    purchase_price: '5000',
    current_cage_id: '',
    season_id: '',
    override_capacity: false,
    notes: '',
  })

  const [matingForm, setMatingForm] = useState({
    sire_id: '',
    mating_date: new Date().toISOString().slice(0, 10),
    expected_due_date: '',
    notes: '',
  })

  const [deliveryForm, setDeliveryForm] = useState({
    actual_delivery_date: new Date().toISOString().slice(0, 10),
    male_kids_count: '1',
    female_kids_count: '1',
    stillborn_count: '0',
    auto_register_kids: true,
    kid_initial_weight_kg: '2.5',
    kid_target_weight_kg: '25',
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
    queryKey: ['goats', page, search, speciesFilter, purposeFilter, seasonFilter, cageFilter, saleFilter],
    queryFn: async () => {
      const p = new URLSearchParams({ page: String(page), page_size: '20' })
      if (search) p.set('search', search)
      if (speciesFilter) p.set('species', speciesFilter)
      if (purposeFilter === 'for_sale') p.set('for_sale_only', 'true')
      if (purposeFilter === 'breeding') p.set('for_sale_only', 'false')
      if (seasonFilter) p.set('season_id', seasonFilter)
      if (cageFilter) p.set('cage_id', cageFilter)
      if (saleFilter) p.set('sale_status', saleFilter)
      return (await api.get(`/goats?${p.toString()}`)).data
    },
  })

  const { data: breedingData, isLoading: breedingLoading } = useQuery<BreedingMonitorResponse>({
    queryKey: ['breeding-monitor', speciesFilter, breedingStatusFilter, search],
    queryFn: async () => {
      const p = new URLSearchParams()
      if (speciesFilter) p.set('species', speciesFilter)
      if (breedingStatusFilter) p.set('status_filter', breedingStatusFilter)
      if (search) p.set('search', search)
      return (await api.get(`/breeding/monitor?${p.toString()}`)).data
    },
  })

  const { data: liveMales } = useQuery<PaginatedResponse<Goat>>({
    queryKey: ['goats-live-males'],
    queryFn: async () => (await api.get('/goats?gender=Male&include_sold=false&page_size=200')).data,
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
          species: form.species,
          breed: form.breed,
          gender: form.gender,
          purpose: form.purpose,
          is_for_sale: form.purpose !== 'Breeding',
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
      setFeedback(`Registered ${created.species} ${created.goat_code} (${created.purpose}) with QR code.`)
      setErrorMsg(null)
      qc.invalidateQueries({ queryKey: ['goats'] })
      qc.invalidateQueries({ queryKey: ['cages'] })
      qc.invalidateQueries({ queryKey: ['breeding-monitor'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to register animal.'),
  })

  const matingMut = useMutation({
    mutationFn: async () => {
      if (!matingTarget) return null
      return (
        await api.post('/breeding/records', {
          dam_id: matingTarget.goat_id,
          sire_id: matingForm.sire_id ? Number(matingForm.sire_id) : null,
          mating_date: matingForm.mating_date || null,
          expected_due_date: matingForm.expected_due_date || null,
          status: 'Bred / Pregnant',
          notes: matingForm.notes || null,
        })
      ).data
    },
    onSuccess: (res) => {
      setMatingTarget(null)
      setErrorMsg(null)
      setFeedback(`Recorded mating/pregnancy ${res?.record?.breeding_code} for ${matingTarget?.goat_code}. Expected due: ${res?.record?.expected_due_date || '150 days'}.`)
      qc.invalidateQueries({ queryKey: ['breeding-monitor'] })
      qc.invalidateQueries({ queryKey: ['goat-profile'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to record mating.'),
  })

  const deliveryMut = useMutation({
    mutationFn: async () => {
      if (!deliveryTarget) return null
      const payload = {
        actual_delivery_date: deliveryForm.actual_delivery_date,
        status: 'Delivered',
        male_kids_count: Number(deliveryForm.male_kids_count || 0),
        female_kids_count: Number(deliveryForm.female_kids_count || 0),
        stillborn_count: Number(deliveryForm.stillborn_count || 0),
        auto_register_kids: deliveryForm.auto_register_kids,
        kid_initial_weight_kg: Number(deliveryForm.kid_initial_weight_kg || 2.5),
        kid_target_weight_kg: Number(deliveryForm.kid_target_weight_kg || 25),
        notes: deliveryForm.notes || null,
      }
      if (deliveryTarget.active_breeding_id) {
        return (await api.put(`/breeding/records/${deliveryTarget.active_breeding_id}/deliver`, payload)).data
      }
      return (
        await api.post('/breeding/records', {
          dam_id: deliveryTarget.goat_id,
          ...payload,
        })
      ).data
    },
    onSuccess: (res) => {
      const codes = res?.created_kid_codes || []
      setDeliveryTarget(null)
      setErrorMsg(null)
      setFeedback(
        codes.length > 0
          ? `Recorded birth for ${deliveryTarget?.goat_code}. Auto-registered ${codes.length} kid(s)/lamb(s): ${codes.join(', ')} (Males: For Sale, Females: Breeding).`
          : `Recorded birth for ${deliveryTarget?.goat_code}.`
      )
      qc.invalidateQueries({ queryKey: ['breeding-monitor'] })
      qc.invalidateQueries({ queryKey: ['goats'] })
      qc.invalidateQueries({ queryKey: ['goat-profile'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to record delivery.'),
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
          <h1 className="text-2xl font-bold tracking-tight">Goats &amp; Sheep Management</h1>
          <p className="text-sm text-muted-foreground">
            Goat &amp; Sheep profiles, breeding females (not for sale), sellable males, and 2x/year kidding/lambing monitor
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
            <Plus className="h-4 w-4" /> Register Animal
          </Button>
        </div>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as 'registry' | 'breeding')}>
        <TabsList>
          <TabsTrigger value="registry">All Goats &amp; Sheep</TabsTrigger>
          <TabsTrigger value="breeding" className="gap-1.5">
            <Baby className="h-4 w-4" /> Breeding &amp; 2x/Year Monitor
            {(breedingData?.summary?.due_soon_count || 0) + (breedingData?.summary?.overdue_breeding_count || 0) > 0 && (
              <Badge variant="warning" className="ml-1">
                {(breedingData?.summary?.due_soon_count || 0) + (breedingData?.summary?.overdue_breeding_count || 0)}
              </Badge>
            )}
          </TabsTrigger>
        </TabsList>

        <TabsContent value="registry" className="space-y-4">
      {/* Filters */}
      <Card>
        <CardContent className="p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
          <div className="relative lg:col-span-2">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-muted-foreground" />
            <Input
              placeholder="Search ID, name, breed..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(1)
              }}
              className="pl-9"
            />
          </div>
          <SelectField
            value={speciesFilter}
            onChange={(e) => {
              setSpeciesFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Species (Goat &amp; Sheep)</option>
            <option value="Goat">Goat</option>
            <option value="Sheep">Sheep</option>
          </SelectField>
          <SelectField
            value={purposeFilter}
            onChange={(e) => {
              setPurposeFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Purposes</option>
            <option value="for_sale">For Sale (Male / Sale)</option>
            <option value="breeding">Breeding (Not for Sale)</option>
          </SelectField>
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
            value={saleFilter}
            onChange={(e) => {
              setSaleFilter(e.target.value)
              setPage(1)
            }}
          >
            <option value="">All Sale Statuses</option>
            <option value="Available">Available</option>
            <option value="Ready for Sale">Ready for Sale</option>
            <option value="Not for Sale">Not for Sale</option>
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
                      <div className="flex items-center gap-1.5">
                        <span className="font-semibold">{g.goat_code}</span>
                        <Badge variant={g.species === 'Sheep' ? 'secondary' : 'outline'} className="text-[10px]">
                          {g.species || 'Goat'}
                        </Badge>
                      </div>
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
                            : g.sale_status === 'Not for Sale'
                              ? 'warning'
                              : g.sale_status === 'Sold'
                                ? 'secondary'
                                : 'outline'
                        }
                      >
                        {g.sale_status}
                      </Badge>
                      <div className="text-[11px] text-muted-foreground mt-0.5">
                        {g.is_for_sale ? 'For Sale' : 'Breeding (Maintain)'}
                      </div>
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
        </TabsContent>

        <TabsContent value="breeding" className="space-y-4">
          {/* Summary KPIs */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">Breeding Females</div>
                <div className="text-2xl font-bold mt-1">{breedingData?.summary.total_breeding_females ?? 0}</div>
                <div className="text-xs text-muted-foreground">
                  {breedingData?.summary.goat_females ?? 0} Goats &bull; {breedingData?.summary.sheep_females ?? 0} Sheep
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">Currently Pregnant</div>
                <div className="text-2xl font-bold mt-1 text-emerald-600">{breedingData?.summary.pregnant_count ?? 0}</div>
                <div className="text-xs text-muted-foreground">~150 day gestation</div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">Due Within 15 Days</div>
                <div className="text-2xl font-bold mt-1 text-amber-600">{breedingData?.summary.due_soon_count ?? 0}</div>
                <div className="text-xs text-muted-foreground">Prepare kidding pen</div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">Overdue for Breeding</div>
                <div className="text-2xl font-bold mt-1 text-destructive">{breedingData?.summary.overdue_breeding_count ?? 0}</div>
                <div className="text-xs text-muted-foreground">Target: 2 cycles / year</div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">Kids / Lambs This Year</div>
                <div className="text-2xl font-bold mt-1">{breedingData?.summary.kids_born_this_year ?? 0}</div>
                <div className="text-xs text-muted-foreground">
                  {breedingData?.summary.male_kids_this_year ?? 0}M (Sale) &bull; {breedingData?.summary.female_kids_this_year ?? 0}F (Breed)
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Breeding Monitor Filters */}
          <Card>
            <CardContent className="p-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="relative">
                <Search className="h-4 w-4 absolute left-3 top-2.5 text-muted-foreground" />
                <Input
                  placeholder="Search female ID, name, breed..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="pl-9"
                />
              </div>
              <SelectField value={speciesFilter} onChange={(e) => setSpeciesFilter(e.target.value)}>
                <option value="">All Species (Goat &amp; Sheep)</option>
                <option value="Goat">Goat</option>
                <option value="Sheep">Sheep</option>
              </SelectField>
              <SelectField value={breedingStatusFilter} onChange={(e) => setBreedingStatusFilter(e.target.value)}>
                <option value="">All Monitoring Statuses</option>
                <option value="Due Soon">Due Soon (&le;15d)</option>
                <option value="Overdue Delivery">Overdue Delivery</option>
                <option value="Pregnant">Pregnant</option>
                <option value="Overdue for Breeding">Overdue for Breeding</option>
                <option value="Ready for Breeding">Ready for Breeding</option>
                <option value="Recovery / Lactating">Recovery / Lactating</option>
                <option value="Target Met (2/2)">Target Met (2/2 This Year)</option>
              </SelectField>
            </CardContent>
          </Card>

          {/* Female Breeding Monitor Table */}
          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Female (Dam)</TableHead>
                    <TableHead>2x / Year Progress</TableHead>
                    <TableHead>Monitoring Status</TableHead>
                    <TableHead>Last Delivery &amp; Offspring</TableHead>
                    <TableHead>Due Date / Next Breeding</TableHead>
                    <TableHead className="text-right">Breeding Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {breedingLoading ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-center py-8 text-muted-foreground">
                        Loading breeding monitor...
                      </TableCell>
                    </TableRow>
                  ) : (breedingData?.females || []).length === 0 ? (
                    <TableRow>
                      <TableCell colSpan={6} className="text-center py-8 text-muted-foreground">
                        No female animals matched your filters.
                      </TableCell>
                    </TableRow>
                  ) : (
                    breedingData?.females.map((f) => (
                      <TableRow key={f.goat_id}>
                        <TableCell>
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => setSelectedGoatId(f.goat_id)}
                              className="font-semibold hover:underline text-left"
                            >
                              {f.goat_code}
                            </button>
                            <Badge variant={f.species === 'Sheep' ? 'secondary' : 'outline'} className="text-[10px]">
                              {f.species}
                            </Badge>
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {f.breed} &bull; {f.cage_number || 'Unassigned'} &bull; Not for Sale
                          </div>
                        </TableCell>
                        <TableCell>
                          <div className="font-semibold">
                            {f.deliveries_this_year} / {f.yearly_target} <span className="text-xs font-normal text-muted-foreground">this year</span>
                          </div>
                          <div className="text-xs text-muted-foreground">Lifetime: {f.total_deliveries} births</div>
                        </TableCell>
                        <TableCell>
                          <Badge
                            variant={
                              f.monitoring_status === 'Target Met (2/2)' || f.monitoring_status === 'Pregnant'
                                ? 'success'
                                : f.monitoring_status === 'Due Soon' || f.monitoring_status === 'Recovery / Lactating'
                                  ? 'warning'
                                  : f.monitoring_status === 'Overdue Delivery' || f.monitoring_status === 'Overdue for Breeding'
                                    ? 'destructive'
                                    : 'outline'
                            }
                          >
                            {f.monitoring_status}
                          </Badge>
                        </TableCell>
                        <TableCell>
                          <div className="text-xs">{f.last_delivery_date || 'No births yet'}</div>
                          <div className="text-xs text-muted-foreground">
                            Kids: {f.total_kids_born} ({f.total_male_kids}M / {f.total_female_kids}F)
                          </div>
                        </TableCell>
                        <TableCell>
                          {f.expected_due_date ? (
                            <div className="text-xs">
                              <span className="font-medium">Due: {f.expected_due_date}</span>
                              {f.days_until_due !== null && f.days_until_due !== undefined && (
                                <div className="text-muted-foreground">
                                  {f.days_until_due >= 0 ? `${f.days_until_due}d left` : `${Math.abs(f.days_until_due)}d overdue`}
                                </div>
                              )}
                            </div>
                          ) : (
                            <div className="text-xs text-muted-foreground">
                              Next breed: {f.next_recommended_breeding_date || 'Now'}
                            </div>
                          )}
                        </TableCell>
                        <TableCell className="text-right space-x-1">
                          {!f.active_breeding_id && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setMatingForm({
                                  sire_id: '',
                                  mating_date: new Date().toISOString().slice(0, 10),
                                  expected_due_date: '',
                                  notes: '',
                                })
                                setMatingTarget(f)
                              }}
                            >
                              <HeartHandshake className="h-3.5 w-3.5" /> Breed
                            </Button>
                          )}
                          <Button
                            variant={f.active_breeding_id ? 'default' : 'outline'}
                            size="sm"
                            onClick={() => {
                              setDeliveryForm({
                                actual_delivery_date: new Date().toISOString().slice(0, 10),
                                male_kids_count: '1',
                                female_kids_count: '1',
                                stillborn_count: '0',
                                auto_register_kids: true,
                                kid_initial_weight_kg: '2.5',
                                kid_target_weight_kg: '25',
                                notes: '',
                              })
                              setDeliveryTarget(f)
                            }}
                          >
                            <Baby className="h-3.5 w-3.5" /> Record Birth
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* Register Animal Modal */}
      <Dialog open={addOpen} onOpenChange={setAddOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Register New Goat / Sheep</DialogTitle>
          </DialogHeader>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <Label>Animal ID (leave blank for auto)</Label>
              <Input value={form.goat_code} onChange={(e) => setForm({ ...form, goat_code: e.target.value })} placeholder="G0201" />
            </div>
            <div>
              <Label>Name / Identification</Label>
              <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Boer Buck #1" />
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
              <Label>Gender</Label>
              <SelectField
                value={form.gender}
                onChange={(e) => {
                  const g = e.target.value
                  setForm({ ...form, gender: g, purpose: g === 'Female' ? 'Breeding' : 'Sale' })
                }}
              >
                <option value="Male">Male</option>
                <option value="Female">Female</option>
              </SelectField>
            </div>
            <div>
              <Label>Purpose &amp; Sale Rule</Label>
              <SelectField value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })}>
                <option value="Sale">For Sale (Sellable)</option>
                <option value="Breeding">Breeding (Maintain · Not for Sale)</option>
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
              {createMut.isPending ? 'Saving...' : 'Save Animal'}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Goat Profile Modal */}
      <Dialog open={selectedGoatId !== null} onOpenChange={(o) => !o && setSelectedGoatId(null)}>
        <DialogContent className="max-w-3xl">
          <DialogHeader>
            <DialogTitle>
              {profileData?.goat?.species || 'Goat'} Profile: {profileData?.goat?.goat_code} ({profileData?.goat?.breed})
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
                    <span className="text-muted-foreground text-xs block">Species / Gender / Age</span>
                    <strong>
                      {profileData.goat.species || 'Goat'} &bull; {profileData.goat.gender} &bull; {profileData.goat.age_group}
                    </strong>
                  </div>
                  <div>
                    <span className="text-muted-foreground text-xs block">Purpose / Sale Rule</span>
                    <strong>
                      {profileData.goat.is_for_sale ? 'For Sale' : 'Breeding (Not for Sale)'}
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

              {(profileData.breeding_records?.length > 0 || profileData.offspring?.length > 0) && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <Card>
                    <CardHeader className="py-3">
                      <CardTitle className="text-sm">Breeding History ({profileData.breeding_records?.length || 0})</CardTitle>
                    </CardHeader>
                    <CardContent className="p-0 max-h-40 overflow-y-auto">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>Code</TableHead>
                            <TableHead>Mating / Due</TableHead>
                            <TableHead>Status / Kids</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {(profileData.breeding_records || []).map((b: any) => (
                            <TableRow key={b.id}>
                              <TableCell className="text-xs font-medium">{b.breeding_code}</TableCell>
                              <TableCell className="text-xs">{b.actual_delivery_date || b.expected_due_date || b.mating_date || '-'}</TableCell>
                              <TableCell className="text-xs">
                                {b.status} {b.kids_born_count > 0 ? `(${b.male_kids_count}M/${b.female_kids_count}F)` : ''}
                              </TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader className="py-3">
                      <CardTitle className="text-sm">Offspring ({profileData.offspring?.length || 0})</CardTitle>
                    </CardHeader>
                    <CardContent className="p-0 max-h-40 overflow-y-auto">
                      <Table>
                        <TableHeader>
                          <TableRow>
                            <TableHead>ID</TableHead>
                            <TableHead>Gender</TableHead>
                            <TableHead>Rule</TableHead>
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {(profileData.offspring || []).map((k: any) => (
                            <TableRow key={k.id}>
                              <TableCell className="text-xs font-medium">{k.goat_code}</TableCell>
                              <TableCell className="text-xs">{k.gender}</TableCell>
                              <TableCell className="text-xs">{k.is_for_sale ? 'For Sale' : 'Breeding'}</TableCell>
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </CardContent>
                  </Card>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>

      {/* Record Mating / Pregnancy Modal */}
      <Dialog open={matingTarget !== null} onOpenChange={(o) => !o && setMatingTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>
              Record Mating: {matingTarget?.goat_code} ({matingTarget?.species})
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Sire (Male {matingTarget?.species})</Label>
              <SelectField value={matingForm.sire_id} onChange={(e) => setMatingForm({ ...matingForm, sire_id: e.target.value })}>
                <option value="">-- Optional / External Sire --</option>
                {(liveMales?.items || [])
                  .filter((m) => !matingTarget || m.species === matingTarget.species)
                  .map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.goat_code} ({m.breed})
                    </option>
                  ))}
              </SelectField>
            </div>
            <div>
              <Label>Mating Date</Label>
              <Input
                type="date"
                value={matingForm.mating_date}
                onChange={(e) => setMatingForm({ ...matingForm, mating_date: e.target.value })}
              />
            </div>
            <div>
              <Label>Expected Due Date (leave blank for +150 days)</Label>
              <Input
                type="date"
                value={matingForm.expected_due_date}
                onChange={(e) => setMatingForm({ ...matingForm, expected_due_date: e.target.value })}
              />
            </div>
            <div>
              <Label>Notes</Label>
              <Textarea value={matingForm.notes} onChange={(e) => setMatingForm({ ...matingForm, notes: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setMatingTarget(null)}>
              Cancel
            </Button>
            <Button onClick={() => matingMut.mutate()} disabled={matingMut.isPending}>
              {matingMut.isPending ? 'Saving...' : 'Save Mating'}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Record Birth / Delivery Modal */}
      <Dialog open={deliveryTarget !== null} onOpenChange={(o) => !o && setDeliveryTarget(null)}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>
              Record Birth (Kidding / Lambing): {deliveryTarget?.goat_code}
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-3">
            <div>
              <Label>Delivery Date</Label>
              <Input
                type="date"
                value={deliveryForm.actual_delivery_date}
                onChange={(e) => setDeliveryForm({ ...deliveryForm, actual_delivery_date: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <Label>Male Kids (For Sale)</Label>
                <Input
                  type="number"
                  min={0}
                  value={deliveryForm.male_kids_count}
                  onChange={(e) => setDeliveryForm({ ...deliveryForm, male_kids_count: e.target.value })}
                />
              </div>
              <div>
                <Label>Female Kids (Breeding)</Label>
                <Input
                  type="number"
                  min={0}
                  value={deliveryForm.female_kids_count}
                  onChange={(e) => setDeliveryForm({ ...deliveryForm, female_kids_count: e.target.value })}
                />
              </div>
              <div>
                <Label>Stillborn</Label>
                <Input
                  type="number"
                  min={0}
                  value={deliveryForm.stillborn_count}
                  onChange={(e) => setDeliveryForm({ ...deliveryForm, stillborn_count: e.target.value })}
                />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs">
              <input
                type="checkbox"
                checked={deliveryForm.auto_register_kids}
                onChange={(e) => setDeliveryForm({ ...deliveryForm, auto_register_kids: e.target.checked })}
              />
              Auto-register newborn kids/lambs (Males as For Sale, Females as Breeding · Not for Sale)
            </label>
            {deliveryForm.auto_register_kids && (
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <Label>Birth Weight (kg)</Label>
                  <Input
                    type="number"
                    step="0.1"
                    value={deliveryForm.kid_initial_weight_kg}
                    onChange={(e) => setDeliveryForm({ ...deliveryForm, kid_initial_weight_kg: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Target Weight (kg)</Label>
                  <Input
                    type="number"
                    step="0.1"
                    value={deliveryForm.kid_target_weight_kg}
                    onChange={(e) => setDeliveryForm({ ...deliveryForm, kid_target_weight_kg: e.target.value })}
                  />
                </div>
              </div>
            )}
            <div>
              <Label>Notes</Label>
              <Textarea value={deliveryForm.notes} onChange={(e) => setDeliveryForm({ ...deliveryForm, notes: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setDeliveryTarget(null)}>
              Cancel
            </Button>
            <Button onClick={() => deliveryMut.mutate()} disabled={deliveryMut.isPending}>
              {deliveryMut.isPending ? 'Saving...' : 'Save Birth'}
            </Button>
          </div>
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
