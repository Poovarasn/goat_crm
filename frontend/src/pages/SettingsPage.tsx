import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Mail, Save, Trash2, Upload } from 'lucide-react'
import api from '@/services/api/client'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ConfirmDialog } from '@/components/ui/confirm-dialog'
import { Input, Label, Textarea } from '@/components/ui/input'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

export function SettingsPage() {
  const qc = useQueryClient()
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [clearSampleOpen, setClearSampleOpen] = useState(false)

  const [farmForm, setFarmForm] = useState<any>({
    name: '',
    owner_name: '',
    phone: '',
    email: '',
    address: '',
    city: '',
    state: '',
    gst_enabled: false,
    gstin: '',
    gst_rate: 0,
    invoice_prefix: 'INV',
    financial_year_start_month: 4,
  })

  const [intForm, setIntForm] = useState({
    google_client_id: '',
    google_client_secret: '',
    google_redirect_uri: 'http://localhost:8000/api/v1/auth/google/callback',
    meta_app_id: '',
    meta_app_secret: '',
    meta_redirect_uri: 'http://localhost:8000/api/v1/social-media/meta/callback',
    reminder_offsets_days: '[3, 1, 0]',
    reminder_recipients: '',
    whatsapp_default_country_code: '91',
  })

  const [pricingForm, setPricingForm] = useState({
    price_per_kg_goat_kid: '550',
    price_per_kg_goat_mature: '500',
    price_per_kg_sheep_kid: '520',
    price_per_kg_sheep_mature: '480',
    price_per_animal_goat_kid: '9000',
    price_per_animal_goat_mature: '12000',
    price_per_animal_sheep_kid: '8500',
    price_per_animal_sheep_mature: '11500',
  })

  const [testEmail, setTestEmail] = useState('')

  const { data: farm } = useQuery({
    queryKey: ['farm-profile'],
    queryFn: async () => (await api.get('/settings/farm')).data,
  })
  const { data: googleStatus } = useQuery({
    queryKey: ['google-status'],
    queryFn: async () => (await api.get('/auth/google/status')).data,
  })
  const { data: settingsRows = [] } = useQuery<any[]>({
    queryKey: ['app-settings'],
    queryFn: async () => (await api.get('/settings')).data,
  })
  const { data: sampleStatus } = useQuery({
    queryKey: ['sample-status'],
    queryFn: async () => (await api.get('/settings/sample-data/status')).data,
  })

  useEffect(() => {
    if (farm) setFarmForm(farm)
  }, [farm])

  useEffect(() => {
    if (settingsRows.length) {
      const map: Record<string, string> = {}
      settingsRows.forEach((r) => {
        if (r.value) map[r.key] = r.value
      })
      setIntForm((prev) => ({
        ...prev,
        google_client_id: map.google_client_id || prev.google_client_id,
        google_client_secret: map.google_client_secret || '',
        google_redirect_uri: map.google_redirect_uri || prev.google_redirect_uri,
        meta_app_id: map.meta_app_id || prev.meta_app_id,
        meta_app_secret: map.meta_app_secret || '',
        meta_redirect_uri: map.meta_redirect_uri || prev.meta_redirect_uri,
        reminder_offsets_days: map.reminder_offsets_days || prev.reminder_offsets_days,
        reminder_recipients: map.reminder_recipients || prev.reminder_recipients,
        whatsapp_default_country_code: map.whatsapp_default_country_code || prev.whatsapp_default_country_code,
      }))
      setPricingForm((prev) => ({
        ...prev,
        price_per_kg_goat_kid: map.price_per_kg_goat_kid || prev.price_per_kg_goat_kid,
        price_per_kg_goat_mature: map.price_per_kg_goat_mature || prev.price_per_kg_goat_mature,
        price_per_kg_sheep_kid: map.price_per_kg_sheep_kid || prev.price_per_kg_sheep_kid,
        price_per_kg_sheep_mature: map.price_per_kg_sheep_mature || prev.price_per_kg_sheep_mature,
        price_per_animal_goat_kid: map.price_per_animal_goat_kid || prev.price_per_animal_goat_kid,
        price_per_animal_goat_mature: map.price_per_animal_goat_mature || prev.price_per_animal_goat_mature,
        price_per_animal_sheep_kid: map.price_per_animal_sheep_kid || prev.price_per_animal_sheep_kid,
        price_per_animal_sheep_mature: map.price_per_animal_sheep_mature || prev.price_per_animal_sheep_mature,
      }))
    }
  }, [settingsRows])

  const saveFarm = useMutation({
    mutationFn: async () =>
      (
        await api.put('/settings/farm', {
          name: farmForm.name,
          owner_name: farmForm.owner_name,
          phone: farmForm.phone,
          email: farmForm.email,
          address: farmForm.address,
          city: farmForm.city,
          state: farmForm.state,
          gst_enabled: Boolean(farmForm.gst_enabled),
          gstin: farmForm.gstin || null,
          gst_rate: Number(farmForm.gst_rate || 0),
          invoice_prefix: farmForm.invoice_prefix,
          financial_year_start_month: Number(farmForm.financial_year_start_month || 4),
        })
      ).data,
    onSuccess: () => {
      setFeedback('Farm profile and billing settings saved.')
      qc.invalidateQueries({ queryKey: ['farm-profile'] })
    },
  })

  const saveSettings = useMutation({
    mutationFn: async () => {
      const payload = [
        { key: 'google_client_id', value: intForm.google_client_id, is_secret: false, category: 'google' },
        { key: 'google_client_secret', value: intForm.google_client_secret, is_secret: true, category: 'google' },
        { key: 'google_redirect_uri', value: intForm.google_redirect_uri, is_secret: false, category: 'google' },
        { key: 'meta_app_id', value: intForm.meta_app_id, is_secret: false, category: 'social' },
        { key: 'meta_app_secret', value: intForm.meta_app_secret, is_secret: true, category: 'social' },
        { key: 'meta_redirect_uri', value: intForm.meta_redirect_uri, is_secret: false, category: 'social' },
        { key: 'reminder_offsets_days', value: intForm.reminder_offsets_days, is_secret: false, category: 'notifications' },
        { key: 'reminder_recipients', value: intForm.reminder_recipients, is_secret: false, category: 'notifications' },
        { key: 'whatsapp_default_country_code', value: intForm.whatsapp_default_country_code, is_secret: false, category: 'whatsapp' },
      ]
      return (await api.put('/settings', payload)).data
    },
    onSuccess: () => {
      setErrorMsg(null)
      setFeedback('Encrypted integration credentials & notification settings saved.')
      qc.invalidateQueries({ queryKey: ['app-settings'] })
      qc.invalidateQueries({ queryKey: ['google-status'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to save settings.'),
  })

  const savePricing = useMutation({
    mutationFn: async () => {
      const payload = Object.entries(pricingForm).map(([key, value]) => ({
        key,
        value: String(value || '0'),
        is_secret: false,
        category: 'pricing',
      }))
      return (await api.put('/settings', payload)).data
    },
    onSuccess: () => {
      setErrorMsg(null)
      setFeedback('Default Goat & Sheep sale prices saved.')
      qc.invalidateQueries({ queryKey: ['app-settings'] })
      qc.invalidateQueries({ queryKey: ['pricing-defaults'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Failed to save pricing defaults.'),
  })

  const connectGmail = async () => {
    try {
      const res = await api.get('/auth/google/authorize?purpose=gmail')
      window.location.href = res.data.authorization_url
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Save Google Client ID and Secret first.')
    }
  }

  const sendTestEmail = async () => {
    if (!testEmail) return
    const res = await api.post('/notifications/test-email', { recipient_email: testEmail })
    setFeedback(`Email status: ${res.data.status}${res.data.error_message ? ` (${res.data.error_message})` : ''}`)
  }

  const clearSampleMut = useMutation({
    mutationFn: async () => (await api.delete('/settings/sample-data')).data,
    onSuccess: (res) => {
      setClearSampleOpen(false)
      setFeedback(res.message)
      qc.invalidateQueries()
    },
  })

  const reseedMut = useMutation({
    mutationFn: async () => (await api.post('/settings/sample-data/reseed')).data,
    onSuccess: (res) => {
      setFeedback(res.message)
      qc.invalidateQueries()
    },
  })

  const uploadLogo = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    await api.post('/settings/farm/logo', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    qc.invalidateQueries({ queryKey: ['farm-profile'] })
    setFeedback('Farm logo updated.')
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Application Settings</h1>
        <p className="text-sm text-muted-foreground">
          Configure farm profile, GST/invoice numbering, encrypted OAuth keys, Gmail reminders, and sample data
        </p>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <Tabs defaultValue="farm">
        <TabsList>
          <TabsTrigger value="farm">Farm &amp; Billing</TabsTrigger>
          <TabsTrigger value="pricing">Default Sale Pricing</TabsTrigger>
          <TabsTrigger value="integrations">Google, Gmail &amp; Meta OAuth</TabsTrigger>
          <TabsTrigger value="sample">Sample Data</TabsTrigger>
        </TabsList>

        <TabsContent value="pricing">
          <Card>
            <CardHeader>
              <CardTitle>Default Sale Pricing (Goat &amp; Sheep by Age)</CardTitle>
              <CardDescription>
                These default rates auto-fill in Create Goat Sale based on the selected species (Goat / Sheep) and age group (Kid / Mature).
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div>
                <h3 className="text-sm font-semibold mb-3">Default Price per Kilogram (INR / kg)</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <div>
                    <Label>Goat — Kid (INR / kg)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_kg_goat_kid} onChange={(e) => setPricingForm({ ...pricingForm, price_per_kg_goat_kid: e.target.value })} />
                  </div>
                  <div>
                    <Label>Goat — Mature (INR / kg)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_kg_goat_mature} onChange={(e) => setPricingForm({ ...pricingForm, price_per_kg_goat_mature: e.target.value })} />
                  </div>
                  <div>
                    <Label>Sheep — Kid (INR / kg)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_kg_sheep_kid} onChange={(e) => setPricingForm({ ...pricingForm, price_per_kg_sheep_kid: e.target.value })} />
                  </div>
                  <div>
                    <Label>Sheep — Mature (INR / kg)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_kg_sheep_mature} onChange={(e) => setPricingForm({ ...pricingForm, price_per_kg_sheep_mature: e.target.value })} />
                  </div>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold mb-3">Default Price per Animal (INR / head)</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  <div>
                    <Label>Goat — Kid (INR)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_animal_goat_kid} onChange={(e) => setPricingForm({ ...pricingForm, price_per_animal_goat_kid: e.target.value })} />
                  </div>
                  <div>
                    <Label>Goat — Mature (INR)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_animal_goat_mature} onChange={(e) => setPricingForm({ ...pricingForm, price_per_animal_goat_mature: e.target.value })} />
                  </div>
                  <div>
                    <Label>Sheep — Kid (INR)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_animal_sheep_kid} onChange={(e) => setPricingForm({ ...pricingForm, price_per_animal_sheep_kid: e.target.value })} />
                  </div>
                  <div>
                    <Label>Sheep — Mature (INR)</Label>
                    <Input type="number" step="1" min="0" value={pricingForm.price_per_animal_sheep_mature} onChange={(e) => setPricingForm({ ...pricingForm, price_per_animal_sheep_mature: e.target.value })} />
                  </div>
                </div>
              </div>

              <Button onClick={() => savePricing.mutate()} disabled={savePricing.isPending}>
                <Save className="h-4 w-4" />
                {savePricing.isPending ? 'Saving...' : 'Save Default Pricing'}
              </Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="farm">
          <Card>
            <CardHeader>
              <CardTitle>Farm Profile &amp; Invoice Configuration</CardTitle>
              <CardDescription>Default currency is Indian Rupees (₹). GST is optional.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <Label>Farm Name</Label>
                  <Input value={farmForm.name || ''} onChange={(e) => setFarmForm({ ...farmForm, name: e.target.value })} />
                </div>
                <div>
                  <Label>Owner / Manager Name</Label>
                  <Input value={farmForm.owner_name || ''} onChange={(e) => setFarmForm({ ...farmForm, owner_name: e.target.value })} />
                </div>
                <div>
                  <Label>Phone</Label>
                  <Input value={farmForm.phone || ''} onChange={(e) => setFarmForm({ ...farmForm, phone: e.target.value })} />
                </div>
                <div>
                  <Label>Email</Label>
                  <Input value={farmForm.email || ''} onChange={(e) => setFarmForm({ ...farmForm, email: e.target.value })} />
                </div>
                <div className="md:col-span-2">
                  <Label>Address</Label>
                  <Textarea value={farmForm.address || ''} onChange={(e) => setFarmForm({ ...farmForm, address: e.target.value })} />
                </div>
                <div>
                  <Label>Invoice Prefix</Label>
                  <Input value={farmForm.invoice_prefix || 'INV'} onChange={(e) => setFarmForm({ ...farmForm, invoice_prefix: e.target.value })} />
                </div>
                <div>
                  <Label>Financial Year Start Month (4 = April)</Label>
                  <Input
                    type="number"
                    min={1}
                    max={12}
                    value={farmForm.financial_year_start_month || 4}
                    onChange={(e) => setFarmForm({ ...farmForm, financial_year_start_month: e.target.value })}
                  />
                </div>
                <div className="flex items-center gap-2 pt-2">
                  <input
                    id="gstEnabled"
                    type="checkbox"
                    checked={Boolean(farmForm.gst_enabled)}
                    onChange={(e) => setFarmForm({ ...farmForm, gst_enabled: e.target.checked })}
                  />
                  <Label htmlFor="gstEnabled">Farm is GST-Registered (Optional GST Billing)</Label>
                </div>
                {farmForm.gst_enabled && (
                  <>
                    <div>
                      <Label>GSTIN</Label>
                      <Input value={farmForm.gstin || ''} onChange={(e) => setFarmForm({ ...farmForm, gstin: e.target.value })} />
                    </div>
                    <div>
                      <Label>GST Rate (%)</Label>
                      <Input type="number" step="0.1" value={farmForm.gst_rate || 0} onChange={(e) => setFarmForm({ ...farmForm, gst_rate: e.target.value })} />
                    </div>
                  </>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-4 pt-2">
                <label className="inline-flex items-center gap-1.5 text-xs border px-3 py-2 rounded-md cursor-pointer hover:bg-muted">
                  <Upload className="h-4 w-4" /> Upload Farm Logo
                  <input type="file" accept="image/*" className="hidden" onChange={uploadLogo} />
                </label>
                <Button onClick={() => saveFarm.mutate()} disabled={saveFarm.isPending}>
                  <Save className="h-4 w-4" /> Save Farm Settings
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="integrations" className="space-y-4">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Google OAuth &amp; Gmail API</CardTitle>
                  <CardDescription>Secrets are encrypted at rest with Fernet and never exposed to the browser.</CardDescription>
                </div>
                <Badge variant={googleStatus?.gmail_send_authorized ? 'success' : 'secondary'}>
                  {googleStatus?.gmail_send_authorized ? `Gmail Connected (${googleStatus.google_email})` : 'Not Connected'}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <Label>Google Client ID</Label>
                  <Input value={intForm.google_client_id} onChange={(e) => setIntForm({ ...intForm, google_client_id: e.target.value })} />
                </div>
                <div>
                  <Label>Google Client Secret</Label>
                  <Input
                    type="password"
                    placeholder="Enter to update"
                    value={intForm.google_client_secret}
                    onChange={(e) => setIntForm({ ...intForm, google_client_secret: e.target.value })}
                  />
                </div>
                <div>
                  <Label>Reminder Offsets (JSON days before due)</Label>
                  <Input value={intForm.reminder_offsets_days} onChange={(e) => setIntForm({ ...intForm, reminder_offsets_days: e.target.value })} />
                </div>
                <div>
                  <Label>Notification Email Recipients (comma-separated)</Label>
                  <Input
                    value={intForm.reminder_recipients}
                    onChange={(e) => setIntForm({ ...intForm, reminder_recipients: e.target.value })}
                    placeholder="owner@farm.com, vet@clinic.com"
                  />
                </div>
                <div>
                  <Label>Meta App ID (Facebook &amp; Instagram)</Label>
                  <Input value={intForm.meta_app_id} onChange={(e) => setIntForm({ ...intForm, meta_app_id: e.target.value })} />
                </div>
                <div>
                  <Label>Meta App Secret</Label>
                  <Input
                    type="password"
                    placeholder="Enter to update"
                    value={intForm.meta_app_secret}
                    onChange={(e) => setIntForm({ ...intForm, meta_app_secret: e.target.value })}
                  />
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <Button onClick={() => saveSettings.mutate()} disabled={saveSettings.isPending}>
                  <Save className="h-4 w-4" /> Save Integration Credentials
                </Button>
                <Button variant="outline" onClick={connectGmail}>
                  Authorize Gmail Sending via Google OAuth
                </Button>
              </div>

              <div className="border-t pt-4 flex flex-wrap items-end gap-2 max-w-md">
                <div className="flex-1">
                  <Label>Send Test Email</Label>
                  <Input value={testEmail} onChange={(e) => setTestEmail(e.target.value)} placeholder="test@example.com" />
                </div>
                <Button variant="secondary" onClick={sendTestEmail}>
                  <Mail className="h-4 w-4" /> Test Gmail
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="sample">
          <Card>
            <CardHeader>
              <CardTitle>Sample Data Management</CardTitle>
              <CardDescription>
                200 sample goats, 10 cages, and 2 seasons are tagged with <code>is_sample = true</code> so you can remove them anytime without touching real farm records.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="text-sm">
                Current sample goats in database: <strong>{sampleStatus?.sample_goats ?? 0}</strong> (Total goats:{' '}
                <strong>{sampleStatus?.total_goats ?? 0}</strong>)
              </div>
              <div className="flex gap-2">
                <Button variant="destructive" onClick={() => setClearSampleOpen(true)} disabled={!sampleStatus?.has_sample_data}>
                  <Trash2 className="h-4 w-4" /> Delete All Sample Data
                </Button>
                <Button variant="outline" onClick={() => reseedMut.mutate()} disabled={sampleStatus?.has_sample_data}>
                  Seed 200 Sample Goats
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      <ConfirmDialog
        open={clearSampleOpen}
        onOpenChange={setClearSampleOpen}
        title="Delete All Sample Data?"
        description="This removes all sample goats, cages, purchases, sales, expenses, and reminders while keeping your real farm data intact."
        confirmLabel="Delete Sample Data"
        loading={clearSampleMut.isPending}
        onConfirm={() => clearSampleMut.mutate()}
      />
    </div>
  )
}
