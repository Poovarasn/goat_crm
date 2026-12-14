import React, { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ListPlus, Loader2, PlusCircle, Save, Trash2 } from 'lucide-react'
import api from '@/services/api/client'
import type { LucyDraftAction, LucyQuickEntity } from '@/contexts/LucyContext'
import { parseVoiceToFormFields, VoiceMicButton } from '@/components/lucy/voiceUtils'
import { Button } from '@/components/ui/button'
import { Input, Label, SelectField } from '@/components/ui/input'

interface FormOptions {
  seasons: { id: number; name: string }[]
  cages: { id: number; label: string }[]
  suppliers: { id: number; name: string }[]
  customers: { id: number; name: string; phone?: string | null }[]
  medical_categories: { id: number; name: string }[]
  goats: { id: number; goat_code: string; breed: string; species: string; current_weight_kg: number; sale_status?: string }[]
}

const EXPENSE_CATEGORIES = [
  'Feed expenses',
  'Vaccination expenses',
  'Deworming expenses',
  'Liver tonic expenses',
  'Veterinary expenses',
  'Transport',
  'Labor',
  'Maintenance',
  'Other',
]

function buildDefaultState(entity: LucyQuickEntity, p: Record<string, any> = {}): Record<string, any> {
  const today = new Date().toISOString().slice(0, 10)
  switch (entity) {
    case 'purchase':
      return {
        purchase_date: p.purchase_date || today,
        supplier_id: p.supplier_id || '',
        supplier_name: p.supplier_name || '',
        season_id: p.season_id || '',
        cage_id: p.cage_id || '',
        species: p.species || 'Goat',
        breed: p.breed || 'Boer',
        age_group: p.age_group || 'Kid',
        goat_quantity: p.goat_quantity ?? 1,
        male_quantity: p.male_quantity ?? 1,
        female_quantity: p.female_quantity ?? 0,
        avg_weight_kg: p.avg_weight_kg ?? 15,
        target_weight_kg: p.target_weight_kg ?? 25,
        unit_price: p.unit_price ?? 8000,
        discount_percent: p.discount_percent ?? 0,
        discount: p.discount ?? 0,
        transport_expense: p.transport_expense ?? 0,
        other_expense: p.other_expense ?? 0,
        amount_paid: p.amount_paid ?? 0,
        payment_method: p.payment_method || 'Cash',
        auto_generate_goats: p.auto_generate_goats ?? true,
      }
    case 'sale':
      return {
        sale_date: p.sale_date || today,
        customer_id: p.customer_id || '',
        customer_name: p.customer_name || '',
        season_id: p.season_id || '',
        cage_id: p.cage_id || '',
        pricing_method: p.pricing_method || 'per_goat',
        goat_ids_text: p.goat_ids_text || '',
        selected_goat_id: '',
        goat_ids: p.goat_ids || [],
        unit_price: p.unit_price ?? 12000,
        discount: p.discount ?? 0,
        transport_charges: p.transport_charges ?? 0,
        advance_received: p.advance_received ?? 0,
        payment_method: p.payment_method || 'Cash',
        notes: p.notes || '',
      }
    case 'goat':
      return {
        species: p.species || 'Goat',
        breed: p.breed || 'Boer',
        gender: p.gender || 'Male',
        purpose: p.purpose || 'Sale',
        age_group: p.age_group || 'Kid',
        name: p.name || '',
        goat_code: p.goat_code || '',
        initial_weight_kg: p.initial_weight_kg ?? 12,
        target_weight_kg: p.target_weight_kg ?? 25,
        purchase_price: p.purchase_price ?? 0,
        purchase_date: p.purchase_date || today,
        season_id: p.season_id || '',
        current_cage_id: p.current_cage_id || '',
        supplier_id: p.supplier_id || '',
        health_status: p.health_status || 'Healthy',
        notes: p.notes || '',
      }
    case 'expense':
      return {
        expense_date: p.expense_date || today,
        category: p.category || 'Feed expenses',
        description: p.description || '',
        amount: p.amount ?? '',
        payment_method: p.payment_method || 'Cash',
        recipient_name: p.recipient_name || '',
        season_id: p.season_id || '',
        cage_id: p.cage_id || '',
        notes: p.notes || '',
      }
    case 'weight':
      return {
        goat_id: p.goat_id || '',
        measurement_date: p.measurement_date || today,
        current_weight_kg: p.current_weight_kg ?? '',
        target_weight_kg: p.target_weight_kg ?? '',
        notes: p.notes || '',
      }
    case 'medical':
      return {
        category_id: p.category_id || '',
        medicine_name: p.medicine_name || '',
        goat_id: p.goat_id || '',
        cage_id: p.cage_id || '',
        season_id: p.season_id || '',
        status: p.status || 'Scheduled',
        administered_date: p.administered_date || today,
        next_due_date: p.next_due_date || '',
        dosage: p.dosage || '',
        cost: p.cost ?? 0,
        administered_by: p.administered_by || '',
        notes: p.notes || '',
      }
    case 'cage':
      return {
        cage_number: p.cage_number || '',
        name: p.name || '',
        shed_name: p.shed_name || 'Main Shed',
        max_capacity: p.max_capacity ?? 25,
        status: p.status || 'Active',
        purchase_cost: p.purchase_cost ?? 0,
        maintenance_notes: p.maintenance_notes || '',
      }
    case 'season':
      return {
        name: p.name || '',
        code: p.code || '',
        start_date: p.start_date || today,
        expected_sale_date: p.expected_sale_date || '',
        starting_avg_weight_kg: p.starting_avg_weight_kg ?? 12,
        target_weight_kg: p.target_weight_kg ?? 25,
        status: p.status || 'Growing',
        notes: p.notes || '',
      }
    case 'customer':
      return {
        name: p.name || '',
        phone: p.phone || '',
        whatsapp_number: p.whatsapp_number || '',
        email: p.email || '',
        address: p.address || '',
        notes: p.notes || '',
      }
    case 'supplier':
      return {
        name: p.name || '',
        phone: p.phone || '',
        email: p.email || '',
        address: p.address || '',
        notes: p.notes || '',
      }
    case 'reminder':
      return {
        title: p.title || '',
        reminder_type: p.reminder_type || 'general',
        due_date: p.due_date || today,
        remind_on_date: p.remind_on_date || today,
        send_email: p.send_email ?? true,
        message: p.message || '',
      }
  }
}

function summarizeItem(entity: LucyQuickEntity, item: Record<string, any>): string {
  switch (entity) {
    case 'purchase':
      return `${item.goat_quantity}x ${item.species} (${item.breed}) @ ₹${item.unit_price}`
    case 'sale':
      return `Sale ${item.pricing_method} · ${(item.goat_ids || []).length} goats @ ₹${item.unit_price}`
    case 'goat':
      return `${item.species} · ${item.breed} (${item.gender}, ${item.initial_weight_kg} kg)`
    case 'expense':
      return `${item.category} — ₹${item.amount || 0} (${item.description || 'No desc'})`
    case 'weight':
      return `Goat #${item.goat_id} — ${item.current_weight_kg} kg`
    case 'medical':
      return `${item.medicine_name} (${item.status})`
    case 'cage':
      return `${item.cage_number} — ${item.name} (Cap ${item.max_capacity})`
    case 'season':
      return `${item.name} (Target ${item.target_weight_kg} kg)`
    case 'customer':
      return `${item.name} ${item.phone ? `(${item.phone})` : ''}`
    case 'supplier':
      return `${item.name} ${item.phone ? `(${item.phone})` : ''}`
    case 'reminder':
      return `${item.title} (Due ${item.due_date})`
  }
}

async function submitSingleItem(entity: LucyQuickEntity, form: Record<string, any>, opts?: FormOptions): Promise<string> {
  if (entity === 'purchase') {
    const res = await api.post('/purchases', {
      purchase_date: form.purchase_date,
      supplier_id: form.supplier_id ? Number(form.supplier_id) : null,
      supplier_name: !form.supplier_id && form.supplier_name ? form.supplier_name : null,
      season_id: form.season_id ? Number(form.season_id) : null,
      cage_id: form.cage_id ? Number(form.cage_id) : null,
      species: form.species,
      breed: form.breed,
      age_group: form.age_group,
      goat_quantity: Number(form.goat_quantity),
      male_quantity: Number(form.male_quantity || 0),
      female_quantity: Number(form.female_quantity || 0),
      avg_weight_kg: Number(form.avg_weight_kg),
      target_weight_kg: Number(form.target_weight_kg || 25),
      unit_price: Number(form.unit_price),
      discount_percent: Number(form.discount_percent || 0),
      discount: Number(form.discount || 0),
      transport_expense: Number(form.transport_expense || 0),
      other_expense: Number(form.other_expense || 0),
      amount_paid: Number(form.amount_paid || 0),
      payment_method: form.payment_method,
      auto_generate_goats: Boolean(form.auto_generate_goats),
    })
    return `Saved purchase ${res.data.purchase_code || ''} (${form.goat_quantity} ${form.species})!`
  }

  if (entity === 'sale') {
    const res = await api.post('/sales', {
      sale_date: form.sale_date,
      customer_id: form.customer_id ? Number(form.customer_id) : null,
      customer_name: !form.customer_id && form.customer_name ? form.customer_name : null,
      season_id: form.season_id ? Number(form.season_id) : null,
      cage_id: form.cage_id ? Number(form.cage_id) : null,
      pricing_method: form.pricing_method,
      goat_ids: (form.goat_ids || []).map((x: any) => Number(x)),
      unit_price: Number(form.unit_price || 0),
      discount: Number(form.discount || 0),
      transport_charges: Number(form.transport_charges || 0),
      advance_received: Number(form.advance_received || 0),
      payment_method: form.payment_method,
      notes: form.notes || null,
      generate_invoice: true,
    })
    return `Saved sale ${res.data.sale_code || ''}!`
  }

  if (entity === 'goat') {
    const res = await api.post('/goats', {
      species: form.species,
      breed: form.breed,
      gender: form.gender,
      purpose: form.purpose,
      age_group: form.age_group,
      name: form.name || null,
      goat_code: form.goat_code || null,
      initial_weight_kg: Number(form.initial_weight_kg || 0),
      current_weight_kg: Number(form.initial_weight_kg || 0),
      target_weight_kg: Number(form.target_weight_kg || 25),
      purchase_price: Number(form.purchase_price || 0),
      purchase_date: form.purchase_date || null,
      season_id: form.season_id ? Number(form.season_id) : null,
      current_cage_id: form.current_cage_id ? Number(form.current_cage_id) : null,
      supplier_id: form.supplier_id ? Number(form.supplier_id) : null,
      health_status: form.health_status,
      notes: form.notes || null,
    })
    return `Saved ${res.data.goat_code} (${res.data.breed})!`
  }

  if (entity === 'expense') {
    await api.post('/expenses', {
      expense_date: form.expense_date,
      category: form.category,
      description: form.description,
      amount: Number(form.amount),
      payment_method: form.payment_method,
      recipient_name: form.recipient_name || null,
      season_id: form.season_id ? Number(form.season_id) : null,
      cage_id: form.cage_id ? Number(form.cage_id) : null,
      notes: form.notes || null,
    })
    return `Saved ₹${Number(form.amount).toLocaleString()} expense!`
  }

  if (entity === 'weight') {
    await api.post('/weights', {
      goat_id: Number(form.goat_id),
      measurement_date: form.measurement_date,
      current_weight_kg: Number(form.current_weight_kg),
      target_weight_kg: form.target_weight_kg ? Number(form.target_weight_kg) : null,
      notes: form.notes || null,
    })
    return `Logged ${form.current_weight_kg} kg weight record!`
  }

  if (entity === 'medical') {
    const catId = form.category_id || opts?.medical_categories?.[0]?.id
    await api.post('/medical/records', {
      category_id: Number(catId),
      medicine_name: form.medicine_name,
      goat_id: form.goat_id ? Number(form.goat_id) : null,
      cage_id: form.cage_id ? Number(form.cage_id) : null,
      season_id: form.season_id ? Number(form.season_id) : null,
      status: form.status,
      administered_date: form.administered_date || null,
      next_due_date: form.next_due_date || null,
      dosage: form.dosage || null,
      cost: Number(form.cost || 0),
      administered_by: form.administered_by || null,
      notes: form.notes || null,
    })
    return `Saved medical record: ${form.medicine_name}!`
  }

  if (entity === 'cage') {
    await api.post('/cages', {
      cage_number: form.cage_number,
      name: form.name,
      shed_name: form.shed_name || 'Main Shed',
      max_capacity: Number(form.max_capacity),
      status: form.status,
      purchase_cost: Number(form.purchase_cost || 0),
      maintenance_notes: form.maintenance_notes || null,
    })
    return `Created cage ${form.cage_number} (${form.name})!`
  }

  if (entity === 'season') {
    await api.post('/seasons', {
      name: form.name,
      code: form.code || null,
      start_date: form.start_date,
      expected_sale_date: form.expected_sale_date || null,
      starting_avg_weight_kg: Number(form.starting_avg_weight_kg || 12),
      target_weight_kg: Number(form.target_weight_kg || 25),
      status: form.status,
      notes: form.notes || null,
    })
    return `Created season ${form.name}!`
  }

  if (entity === 'customer') {
    const res = await api.post('/customers', {
      name: form.name,
      phone: form.phone || null,
      whatsapp_number: form.whatsapp_number || null,
      email: form.email || null,
      address: form.address || null,
      notes: form.notes || null,
    })
    return `Added customer ${res.data.name || form.name}!`
  }

  if (entity === 'supplier') {
    const res = await api.post('/suppliers', {
      name: form.name,
      phone: form.phone || null,
      email: form.email || null,
      address: form.address || null,
      notes: form.notes || null,
    })
    return `Added supplier ${res.data.name || form.name}!`
  }

  await api.post('/reminders', {
    title: form.title,
    reminder_type: form.reminder_type,
    due_date: form.due_date,
    remind_on_date: form.remind_on_date || form.due_date,
    send_email: Boolean(form.send_email),
    message: form.message || null,
  })
  return `Created reminder "${form.title}"!`
}

export function LucyQuickAddForm({ action }: { action: LucyDraftAction }) {
  const qc = useQueryClient()
  const { data: opts } = useQuery<FormOptions>({
    queryKey: ['lucy', 'form-options'],
    queryFn: async () => (await api.get('/lucy/form-options')).data,
  })

  const [form, setForm] = useState<Record<string, any>>(() => buildDefaultState(action.entity, action.prefill))
  const [queued, setQueued] = useState<Record<string, any>[]>([])
  const [saving, setSaving] = useState(false)
  const [savedLog, setSavedLog] = useState<string[]>([])
  const [pasteText, setPasteText] = useState('')
  const [focusedField, setFocusedField] = useState<string | null>(null)
  const [voiceNote, setVoiceNote] = useState<string | null>(null)
  const [errMsg, setErrMsg] = useState<string | null>(null)

  const setField = (key: string, val: any) => setForm((prev) => ({ ...prev, [key]: val }))

  const applySmartFill = (raw: string, sourceLabel: string) => {
    const clean = raw.trim()
    if (!clean) return
    setPasteText(clean)
    const patch = parseVoiceToFormFields(action.entity, clean, form, focusedField)
    if (patch.supplier_name) {
      const existing = opts?.suppliers.find((s) => s.name.toLowerCase() === String(patch.supplier_name).toLowerCase())
      if (existing) {
        patch.supplier_id = existing.id
      } else {
        patch.supplier_id = ''
      }
    }
    if (patch.customer_name) {
      const existing = opts?.customers.find((c) => c.name.toLowerCase() === String(patch.customer_name).toLowerCase())
      if (existing) {
        patch.customer_id = existing.id
      } else {
        patch.customer_id = ''
      }
    }
    const keys = Object.keys(patch)
    if (keys.length > 0) {
      setForm((prev) => ({ ...prev, ...patch }))
      setVoiceNote(`${sourceLabel}: filled ${keys.join(', ')}`)
    } else {
      setVoiceNote(`${sourceLabel}: no matching fields found`)
    }
  }

  const handleVoiceFill = (transcript: string) => {
    applySmartFill(transcript, `Heard "${transcript}"`)
  }

  const invalidateAll = () => {
    ['dashboard', 'lucy', 'purchases', 'sales', 'goats', 'expenses', 'weights', 'medical', 'cages', 'seasons', 'customers', 'suppliers', 'reminders'].forEach(
      (k) => qc.invalidateQueries({ queryKey: [k] }),
    )
  }

  const handleQueueItem = () => {
    setErrMsg(null)
    setQueued((prev) => [...prev, { ...form }])
    setForm(buildDefaultState(action.entity))
  }

  const handleSaveCurrent = async (keepAdding: boolean) => {
    setSaving(true)
    setErrMsg(null)
    try {
      const msg = await submitSingleItem(action.entity, form, opts)
      setSavedLog((prev) => [...prev, msg])
      invalidateAll()
      if (keepAdding) {
        setForm(buildDefaultState(action.entity))
      }
    } catch (err: any) {
      setErrMsg(err?.response?.data?.detail || 'Could not save record. Please check required fields.')
    } finally {
      setSaving(false)
    }
  }

  const handleSaveAllQueued = async () => {
    if (queued.length === 0) return
    setSaving(true)
    setErrMsg(null)
    const results: string[] = []
    const remaining: Record<string, any>[] = []
    for (let i = 0; i < queued.length; i++) {
      try {
        const msg = await submitSingleItem(action.entity, queued[i], opts)
        results.push(msg)
      } catch (err: any) {
        remaining.push(...queued.slice(i))
        setErrMsg(`Item #${i + 1} failed: ${err?.response?.data?.detail || 'Check required fields.'}`)
        break
      }
    }
    if (results.length > 0) {
      setSavedLog((prev) => [...prev, ...results])
      invalidateAll()
    }
    setQueued(remaining)
    setSaving(false)
  }

  return (
    <div className="rounded-xl border border-indigo-500/30 bg-muted/20 p-3.5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
          {action.title}
        </div>
        <div className="flex items-center gap-2">
          <VoiceMicButton
            label="Voice Fill"
            onTranscript={handleVoiceFill}
            disabled={saving}
            className="border border-indigo-500/30 bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 hover:bg-indigo-500/20"
          />
          {queued.length > 0 && (
            <span className="rounded-full bg-indigo-500/15 px-2 py-0.5 text-[11px] font-semibold text-indigo-600 dark:text-indigo-400">
              {queued.length} queued
            </span>
          )}
        </div>
      </div>

      <div className="flex gap-1.5">
        <textarea
          rows={2}
          value={pasteText}
          onChange={(e) => setPasteText(e.target.value)}
          onPaste={(e) => {
            const pasted = e.clipboardData.getData('text')
            if (pasted) {
              setTimeout(() => applySmartFill(pasted, 'Pasted'), 0)
            }
          }}
          placeholder="Paste or type details (e.g. Name: Ravi, Phone: 9876543210, Breed: Boer, Weight: 15 kg, Price: 8000)..."
          className="flex-1 rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs outline-none focus:border-indigo-500 resize-none"
        />
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => applySmartFill(pasteText, 'Auto-fill')}
          disabled={!pasteText.trim()}
          className="h-auto px-2.5 text-xs"
        >
          Fill
        </Button>
      </div>

      {voiceNote && (
        <div className="rounded-lg border border-indigo-500/25 bg-indigo-500/5 px-2.5 py-1.5 text-[11px] text-indigo-700 dark:text-indigo-300">
          {voiceNote}
        </div>
      )}

      {savedLog.length > 0 && (
        <div className="space-y-1">
          {savedLog.map((msg, i) => (
            <div
              key={i}
              className="flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-400"
            >
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
              <span>{msg}</span>
            </div>
          ))}
        </div>
      )}

      {queued.length > 0 && (
        <div className="space-y-1.5 rounded-lg border border-border bg-background/70 p-2.5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Queued List ({queued.length})
            </span>
            <Button type="button" size="sm" onClick={handleSaveAllQueued} disabled={saving} className="h-7 text-xs bg-emerald-600 hover:bg-emerald-700 text-white">
              {saving ? <Loader2 className="h-3 w-3 animate-spin" /> : <Save className="h-3 w-3" />}
              Save All ({queued.length})
            </Button>
          </div>
          <ul className="divide-y divide-border text-xs">
            {queued.map((item, idx) => (
              <li key={idx} className="flex items-center justify-between gap-2 py-1">
                <span className="truncate">
                  <strong className="text-muted-foreground mr-1.5">#{idx + 1}</strong>
                  {summarizeItem(action.entity, item)}
                </span>
                <button
                  type="button"
                  onClick={() => setQueued((prev) => prev.filter((_, i) => i !== idx))}
                  className="text-muted-foreground hover:text-destructive p-0.5"
                  title="Remove from list"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <form
        onFocusCapture={(e) => {
          const target = e.target as HTMLElement
          const field = target.getAttribute('data-field')
          if (field) setFocusedField(field)
        }}
        onSubmit={(e) => {
          e.preventDefault()
          handleSaveCurrent(false)
        }}
        className="space-y-3"
      >
        {action.entity === 'purchase' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Purchase Date *</Label>
              <Input type="date" required value={form.purchase_date} onChange={(e) => setField('purchase_date', e.target.value)} />
            </div>
            <div>
              <Label>Supplier</Label>
              <SelectField value={form.supplier_id} onChange={(e) => setField('supplier_id', e.target.value)}>
                <option value="">Or type new supplier below</option>
                {opts?.suppliers.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </SelectField>
            </div>
            {!form.supplier_id && (
              <div className="sm:col-span-2">
                <Label>New Supplier Name *</Label>
                <Input data-field="supplier_name" required={!form.supplier_id} value={form.supplier_name} onChange={(e) => setField('supplier_name', e.target.value)} placeholder="Supplier name" />
              </div>
            )}
            <div>
              <Label>Species *</Label>
              <SelectField value={form.species} onChange={(e) => setField('species', e.target.value)}>
                <option value="Goat">Goat</option>
                <option value="Sheep">Sheep</option>
              </SelectField>
            </div>
            <div>
              <Label>Breed *</Label>
              <Input data-field="breed" required value={form.breed} onChange={(e) => setField('breed', e.target.value)} placeholder="e.g. Boer" />
            </div>
            <div>
              <Label>Quantity *</Label>
              <Input type="number" min="1" required value={form.goat_quantity} onChange={(e) => setField('goat_quantity', e.target.value)} />
            </div>
            <div>
              <Label>Unit Price (₹) *</Label>
              <Input type="number" min="0" step="1" required value={form.unit_price} onChange={(e) => setField('unit_price', e.target.value)} />
            </div>
            <div>
              <Label>Discount (%)</Label>
              <Input
                type="number"
                min="0"
                max="100"
                step="0.01"
                value={form.discount_percent}
                onChange={(e) => {
                  const pct = Number(e.target.value || 0)
                  const sub = Number(form.goat_quantity || 0) * Number(form.unit_price || 0)
                  const amt = sub > 0 ? ((sub * pct) / 100).toFixed(2) : '0'
                  setForm((prev) => ({ ...prev, discount_percent: e.target.value, discount: amt }))
                }}
              />
            </div>
            <div>
              <Label>Discount (₹)</Label>
              <Input
                type="number"
                min="0"
                step="0.01"
                value={form.discount}
                onChange={(e) => {
                  const amt = Number(e.target.value || 0)
                  const sub = Number(form.goat_quantity || 0) * Number(form.unit_price || 0)
                  const pct = sub > 0 ? ((amt / sub) * 100).toFixed(2) : '0'
                  setForm((prev) => ({ ...prev, discount: e.target.value, discount_percent: pct }))
                }}
              />
            </div>
            <div>
              <Label>Male Qty</Label>
              <Input type="number" min="0" value={form.male_quantity} onChange={(e) => setField('male_quantity', e.target.value)} />
            </div>
            <div>
              <Label>Female Qty</Label>
              <Input type="number" min="0" value={form.female_quantity} onChange={(e) => setField('female_quantity', e.target.value)} />
            </div>
            <div>
              <Label>Avg Weight (kg) *</Label>
              <Input type="number" step="0.1" min="0.5" required value={form.avg_weight_kg} onChange={(e) => setField('avg_weight_kg', e.target.value)} />
            </div>
            <div>
              <Label>Amount Paid (₹)</Label>
              <Input type="number" min="0" step="1" value={form.amount_paid} onChange={(e) => setField('amount_paid', e.target.value)} />
            </div>
            <div>
              <Label>Season</Label>
              <SelectField value={form.season_id} onChange={(e) => setField('season_id', e.target.value)}>
                <option value="">Select Season</option>
                {opts?.seasons.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Cage</Label>
              <SelectField value={form.cage_id} onChange={(e) => setField('cage_id', e.target.value)}>
                <option value="">Select Cage</option>
                {opts?.cages.map((c) => (
                  <option key={c.id} value={c.id}>{c.label}</option>
                ))}
              </SelectField>
            </div>
          </div>
        )}

        {action.entity === 'sale' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Sale Date *</Label>
              <Input type="date" required value={form.sale_date} onChange={(e) => setField('sale_date', e.target.value)} />
            </div>
            <div>
              <Label>Customer</Label>
              <SelectField value={form.customer_id} onChange={(e) => setField('customer_id', e.target.value)}>
                <option value="">Or type new customer below</option>
                {opts?.customers.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </SelectField>
            </div>
            {!form.customer_id && (
              <div className="sm:col-span-2">
                <Label>New Customer Name *</Label>
                <Input required={!form.customer_id} value={form.customer_name} onChange={(e) => setField('customer_name', e.target.value)} placeholder="Customer name" />
              </div>
            )}
            <div>
              <Label>Pricing Method *</Label>
              <SelectField value={form.pricing_method} onChange={(e) => setField('pricing_method', e.target.value)}>
                <option value="per_goat">Per Goat</option>
                <option value="per_kg">Per Kg</option>
                <option value="per_cage">Per Cage</option>
              </SelectField>
            </div>
            <div>
              <Label>Unit Price (₹) *</Label>
              <Input type="number" min="0" required value={form.unit_price} onChange={(e) => setField('unit_price', e.target.value)} />
            </div>
            <div className="sm:col-span-2">
              <Label>Add Animal(s) to Sale</Label>
              <div className="flex gap-2">
                <SelectField
                  value={form.selected_goat_id}
                  onChange={(e) => {
                    const id = e.target.value
                    if (id && !(form.goat_ids || []).includes(Number(id))) {
                      setField('goat_ids', [...(form.goat_ids || []), Number(id)])
                    }
                    setField('selected_goat_id', '')
                  }}
                >
                  <option value="">Pick a live animal to add...</option>
                  {opts?.goats.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.goat_code} — {g.breed} ({g.current_weight_kg} kg)
                    </option>
                  ))}
                </SelectField>
              </div>
              {(form.goat_ids || []).length > 0 && (
                <div className="flex flex-wrap gap-1 mt-1.5">
                  {(form.goat_ids as number[]).map((gid) => {
                    const g = opts?.goats.find((x) => x.id === gid)
                    return (
                      <button
                        key={gid}
                        type="button"
                        onClick={() => setField('goat_ids', form.goat_ids.filter((x: number) => x !== gid))}
                        className="rounded-md bg-indigo-500/15 px-2 py-0.5 text-[11px] font-medium text-indigo-600 dark:text-indigo-400"
                        title="Click to remove"
                      >
                        {g ? g.goat_code : `#${gid}`} ×
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
            <div>
              <Label>Advance Received (₹)</Label>
              <Input type="number" min="0" value={form.advance_received} onChange={(e) => setField('advance_received', e.target.value)} />
            </div>
            <div>
              <Label>Payment Method</Label>
              <SelectField value={form.payment_method} onChange={(e) => setField('payment_method', e.target.value)}>
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
                <option value="Bank Transfer">Bank Transfer</option>
              </SelectField>
            </div>
          </div>
        )}

        {action.entity === 'goat' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Species *</Label>
              <SelectField value={form.species} onChange={(e) => setField('species', e.target.value)}>
                <option value="Goat">Goat</option>
                <option value="Sheep">Sheep</option>
              </SelectField>
            </div>
            <div>
              <Label>Breed *</Label>
              <Input required value={form.breed} onChange={(e) => setField('breed', e.target.value)} placeholder="e.g. Boer, Sirohi" />
            </div>
            <div>
              <Label>Gender *</Label>
              <SelectField value={form.gender} onChange={(e) => setField('gender', e.target.value)}>
                <option value="Male">Male</option>
                <option value="Female">Female</option>
              </SelectField>
            </div>
            <div>
              <Label>Purpose</Label>
              <SelectField value={form.purpose} onChange={(e) => setField('purpose', e.target.value)}>
                <option value="Sale">Sale</option>
                <option value="Breeding">Breeding</option>
              </SelectField>
            </div>
            <div>
              <Label>Age Group</Label>
              <SelectField value={form.age_group} onChange={(e) => setField('age_group', e.target.value)}>
                <option value="Kid">Kid</option>
                <option value="Mature">Mature</option>
              </SelectField>
            </div>
            <div>
              <Label>Name / Tag</Label>
              <Input value={form.name} onChange={(e) => setField('name', e.target.value)} placeholder="Optional" />
            </div>
            <div>
              <Label>Initial Weight (kg) *</Label>
              <Input type="number" step="0.1" min="0" required value={form.initial_weight_kg} onChange={(e) => setField('initial_weight_kg', e.target.value)} />
            </div>
            <div>
              <Label>Target Weight (kg) *</Label>
              <Input type="number" step="0.1" min="1" required value={form.target_weight_kg} onChange={(e) => setField('target_weight_kg', e.target.value)} />
            </div>
            <div>
              <Label>Purchase Price (₹)</Label>
              <Input type="number" step="1" min="0" value={form.purchase_price} onChange={(e) => setField('purchase_price', e.target.value)} />
            </div>
            <div>
              <Label>Purchase Date</Label>
              <Input type="date" value={form.purchase_date} onChange={(e) => setField('purchase_date', e.target.value)} />
            </div>
            <div>
              <Label>Season</Label>
              <SelectField value={form.season_id} onChange={(e) => setField('season_id', e.target.value)}>
                <option value="">Select Season</option>
                {opts?.seasons.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Cage</Label>
              <SelectField value={form.current_cage_id} onChange={(e) => setField('current_cage_id', e.target.value)}>
                <option value="">Select Cage</option>
                {opts?.cages.map((c) => (
                  <option key={c.id} value={c.id}>{c.label}</option>
                ))}
              </SelectField>
            </div>
            <div className="sm:col-span-2">
              <Label>Notes</Label>
              <Input value={form.notes} onChange={(e) => setField('notes', e.target.value)} placeholder="Optional notes" />
            </div>
          </div>
        )}

        {action.entity === 'expense' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Expense Date *</Label>
              <Input type="date" required value={form.expense_date} onChange={(e) => setField('expense_date', e.target.value)} />
            </div>
            <div>
              <Label>Category *</Label>
              <SelectField value={form.category} onChange={(e) => setField('category', e.target.value)}>
                {EXPENSE_CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Amount (₹) *</Label>
              <Input type="number" step="0.01" min="1" required value={form.amount} onChange={(e) => setField('amount', e.target.value)} placeholder="e.g. 1500" />
            </div>
            <div>
              <Label>Payment Method</Label>
              <SelectField value={form.payment_method} onChange={(e) => setField('payment_method', e.target.value)}>
                <option value="Cash">Cash</option>
                <option value="UPI">UPI</option>
                <option value="Bank Transfer">Bank Transfer</option>
                <option value="Card">Card</option>
              </SelectField>
            </div>
            <div className="sm:col-span-2">
              <Label>Description *</Label>
              <Input required value={form.description} onChange={(e) => setField('description', e.target.value)} placeholder="What was this expense for?" />
            </div>
            <div>
              <Label>Recipient / Vendor</Label>
              <Input value={form.recipient_name} onChange={(e) => setField('recipient_name', e.target.value)} placeholder="Optional" />
            </div>
            <div>
              <Label>Season</Label>
              <SelectField value={form.season_id} onChange={(e) => setField('season_id', e.target.value)}>
                <option value="">All / General</option>
                {opts?.seasons.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </SelectField>
            </div>
          </div>
        )}

        {action.entity === 'weight' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div className="sm:col-span-2">
              <Label>Animal *</Label>
              <SelectField required value={form.goat_id} onChange={(e) => setField('goat_id', e.target.value)}>
                <option value="">Select Goat / Sheep</option>
                {opts?.goats.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.goat_code} — {g.species} ({g.breed}, {g.current_weight_kg} kg)
                  </option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Measurement Date *</Label>
              <Input type="date" required value={form.measurement_date} onChange={(e) => setField('measurement_date', e.target.value)} />
            </div>
            <div>
              <Label>Current Weight (kg) *</Label>
              <Input type="number" step="0.1" min="0.1" required value={form.current_weight_kg} onChange={(e) => setField('current_weight_kg', e.target.value)} />
            </div>
            <div>
              <Label>Target Weight (kg)</Label>
              <Input type="number" step="0.1" min="1" value={form.target_weight_kg} onChange={(e) => setField('target_weight_kg', e.target.value)} />
            </div>
            <div>
              <Label>Notes</Label>
              <Input value={form.notes} onChange={(e) => setField('notes', e.target.value)} placeholder="Optional" />
            </div>
          </div>
        )}

        {action.entity === 'medical' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Category *</Label>
              <SelectField required value={form.category_id || opts?.medical_categories?.[0]?.id || ''} onChange={(e) => setField('category_id', e.target.value)}>
                {opts?.medical_categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Medicine / Vaccine Name *</Label>
              <Input required value={form.medicine_name} onChange={(e) => setField('medicine_name', e.target.value)} placeholder="e.g. PPR Vaccine" />
            </div>
            <div>
              <Label>Animal (Optional)</Label>
              <SelectField value={form.goat_id} onChange={(e) => setField('goat_id', e.target.value)}>
                <option value="">All / Cage-level</option>
                {opts?.goats.map((g) => (
                  <option key={g.id} value={g.id}>{g.goat_code} ({g.breed})</option>
                ))}
              </SelectField>
            </div>
            <div>
              <Label>Status</Label>
              <SelectField value={form.status} onChange={(e) => setField('status', e.target.value)}>
                <option value="Scheduled">Scheduled</option>
                <option value="Completed">Completed</option>
              </SelectField>
            </div>
            <div>
              <Label>Administered Date</Label>
              <Input type="date" value={form.administered_date} onChange={(e) => setField('administered_date', e.target.value)} />
            </div>
            <div>
              <Label>Next Due Date</Label>
              <Input type="date" value={form.next_due_date} onChange={(e) => setField('next_due_date', e.target.value)} />
            </div>
            <div>
              <Label>Dosage</Label>
              <Input value={form.dosage} onChange={(e) => setField('dosage', e.target.value)} placeholder="e.g. 2 ml" />
            </div>
            <div>
              <Label>Cost (₹)</Label>
              <Input type="number" step="1" min="0" value={form.cost} onChange={(e) => setField('cost', e.target.value)} />
            </div>
          </div>
        )}

        {action.entity === 'cage' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Cage Number *</Label>
              <Input required value={form.cage_number} onChange={(e) => setField('cage_number', e.target.value)} placeholder="e.g. C-11" />
            </div>
            <div>
              <Label>Cage Name *</Label>
              <Input required value={form.name} onChange={(e) => setField('name', e.target.value)} placeholder="e.g. Boer Grower Pen" />
            </div>
            <div>
              <Label>Shed Name</Label>
              <Input value={form.shed_name} onChange={(e) => setField('shed_name', e.target.value)} />
            </div>
            <div>
              <Label>Max Capacity *</Label>
              <Input type="number" min="1" required value={form.max_capacity} onChange={(e) => setField('max_capacity', e.target.value)} />
            </div>
          </div>
        )}

        {action.entity === 'season' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Season Name *</Label>
              <Input required value={form.name} onChange={(e) => setField('name', e.target.value)} placeholder="e.g. Monsoon 2027" />
            </div>
            <div>
              <Label>Start Date *</Label>
              <Input type="date" required value={form.start_date} onChange={(e) => setField('start_date', e.target.value)} />
            </div>
            <div>
              <Label>Starting Avg Weight (kg)</Label>
              <Input type="number" step="0.1" value={form.starting_avg_weight_kg} onChange={(e) => setField('starting_avg_weight_kg', e.target.value)} />
            </div>
            <div>
              <Label>Target Weight (kg) *</Label>
              <Input type="number" step="0.1" required value={form.target_weight_kg} onChange={(e) => setField('target_weight_kg', e.target.value)} />
            </div>
          </div>
        )}

        {(action.entity === 'customer' || action.entity === 'supplier') && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <Label>Name *</Label>
              <Input required value={form.name} onChange={(e) => setField('name', e.target.value)} placeholder="Full name" />
            </div>
            <div>
              <Label>Phone</Label>
              <Input value={form.phone} onChange={(e) => setField('phone', e.target.value)} placeholder="+91..." />
            </div>
            <div>
              <Label>Email</Label>
              <Input type="email" value={form.email} onChange={(e) => setField('email', e.target.value)} placeholder="Optional" />
            </div>
            <div>
              <Label>Address</Label>
              <Input value={form.address} onChange={(e) => setField('address', e.target.value)} placeholder="City / Address" />
            </div>
          </div>
        )}

        {action.entity === 'reminder' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div className="sm:col-span-2">
              <Label>Reminder Title *</Label>
              <Input required value={form.title} onChange={(e) => setField('title', e.target.value)} placeholder="e.g. PPR booster for Cage 2" />
            </div>
            <div>
              <Label>Type</Label>
              <SelectField value={form.reminder_type} onChange={(e) => setField('reminder_type', e.target.value)}>
                <option value="general">General</option>
                <option value="medical">Medical</option>
                <option value="payment">Payment</option>
                <option value="breeding">Breeding</option>
              </SelectField>
            </div>
            <div>
              <Label>Due Date *</Label>
              <Input type="date" required value={form.due_date} onChange={(e) => setField('due_date', e.target.value)} />
            </div>
          </div>
        )}

        {errMsg && <div className="text-xs text-destructive">{errMsg}</div>}

        <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
          <Button type="button" variant="outline" size="sm" onClick={handleQueueItem} disabled={saving} title="Add to pending list and clear form for next item">
            <ListPlus className="h-3.5 w-3.5" /> Add to List
          </Button>
          <Button type="button" variant="secondary" size="sm" onClick={() => handleSaveCurrent(true)} disabled={saving} title="Save this item now and reset form for the next one">
            <PlusCircle className="h-3.5 w-3.5" /> Save &amp; Add Next
          </Button>
          <Button type="submit" size="sm" disabled={saving} className="bg-indigo-600 hover:bg-indigo-700 text-white">
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
            {saving ? 'Saving...' : 'Save'}
          </Button>
        </div>
      </form>
    </div>
  )
}
