import React, { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, Loader2, Save } from 'lucide-react'
import api from '@/services/api/client'
import type { LucyDraftAction } from '@/contexts/LucyContext'
import { Button } from '@/components/ui/button'
import { Input, Label, SelectField } from '@/components/ui/input'

interface FormOptions {
  seasons: { id: number; name: string }[]
  cages: { id: number; label: string }[]
  suppliers: { id: number; name: string }[]
  medical_categories: { id: number; name: string }[]
  goats: { id: number; goat_code: string; breed: string; species: string; current_weight_kg: number }[]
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

export function LucyQuickAddForm({ action }: { action: LucyDraftAction }) {
  const qc = useQueryClient()
  const p = action.prefill || {}
  const today = new Date().toISOString().slice(0, 10)

  const { data: opts } = useQuery<FormOptions>({
    queryKey: ['lucy', 'form-options'],
    queryFn: async () => (await api.get('/lucy/form-options')).data,
  })

  const [saving, setSaving] = useState(false)
  const [savedMsg, setSavedMsg] = useState<string | null>(null)
  const [errMsg, setErrMsg] = useState<string | null>(null)

  // Shared flexible form state
  const [form, setForm] = useState<Record<string, any>>(() => {
    if (action.entity === 'goat') {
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
    }
    if (action.entity === 'expense') {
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
    }
    if (action.entity === 'weight') {
      return {
        goat_id: p.goat_id || '',
        measurement_date: p.measurement_date || today,
        current_weight_kg: p.current_weight_kg ?? '',
        target_weight_kg: p.target_weight_kg ?? '',
        notes: p.notes || '',
      }
    }
    if (action.entity === 'medical') {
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
    }
    if (action.entity === 'customer') {
      return {
        name: p.name || '',
        phone: p.phone || '',
        whatsapp_number: p.whatsapp_number || '',
        email: p.email || '',
        address: p.address || '',
        notes: p.notes || '',
      }
    }
    return {
      title: p.title || '',
      reminder_type: p.reminder_type || 'general',
      due_date: p.due_date || today,
      remind_on_date: p.remind_on_date || today,
      send_email: p.send_email ?? true,
      message: p.message || '',
    }
  })

  const setField = (key: string, val: any) => setForm((prev) => ({ ...prev, [key]: val }))

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setErrMsg(null)
    try {
      if (action.entity === 'goat') {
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
        setSavedMsg(`Saved ${res.data.goat_code} (${res.data.breed})!`)
      } else if (action.entity === 'expense') {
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
        setSavedMsg(`Saved ₹${Number(form.amount).toLocaleString()} expense!`)
      } else if (action.entity === 'weight') {
        await api.post('/weights', {
          goat_id: Number(form.goat_id),
          measurement_date: form.measurement_date,
          current_weight_kg: Number(form.current_weight_kg),
          target_weight_kg: form.target_weight_kg ? Number(form.target_weight_kg) : null,
          notes: form.notes || null,
        })
        setSavedMsg(`Logged ${form.current_weight_kg} kg weight record!`)
      } else if (action.entity === 'medical') {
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
        setSavedMsg(`Saved medical record: ${form.medicine_name}!`)
      } else if (action.entity === 'customer') {
        const res = await api.post('/customers', {
          name: form.name,
          phone: form.phone || null,
          whatsapp_number: form.whatsapp_number || null,
          email: form.email || null,
          address: form.address || null,
          notes: form.notes || null,
        })
        setSavedMsg(`Added customer ${res.data.name || form.name}!`)
      } else if (action.entity === 'reminder') {
        await api.post('/reminders', {
          title: form.title,
          reminder_type: form.reminder_type,
          due_date: form.due_date,
          remind_on_date: form.remind_on_date || form.due_date,
          send_email: Boolean(form.send_email),
          message: form.message || null,
        })
        setSavedMsg(`Created reminder "${form.title}"!`)
      }

      // Refresh live dashboard, lucy insights, and entity caches
      qc.invalidateQueries({ queryKey: ['dashboard'] })
      qc.invalidateQueries({ queryKey: ['lucy'] })
      qc.invalidateQueries({ queryKey: ['goats'] })
      qc.invalidateQueries({ queryKey: ['expenses'] })
      qc.invalidateQueries({ queryKey: ['weights'] })
      qc.invalidateQueries({ queryKey: ['medical'] })
      qc.invalidateQueries({ queryKey: ['customers'] })
      qc.invalidateQueries({ queryKey: ['reminders'] })
    } catch (err: any) {
      setErrMsg(err?.response?.data?.detail || 'Could not save record. Please check required fields.')
    } finally {
      setSaving(false)
    }
  }

  if (savedMsg) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs font-medium text-emerald-700 dark:text-emerald-400">
        <CheckCircle2 className="h-4 w-4 shrink-0" />
        <span>{savedMsg}</span>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="rounded-xl border border-indigo-500/30 bg-muted/20 p-3.5 space-y-3">
      <div className="text-xs font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
        {action.title}
      </div>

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
            <Label>Name / Tag (Optional)</Label>
            <Input value={form.name} onChange={(e) => setField('name', e.target.value)} placeholder="Optional nickname" />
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
          <div>
            <Label>Supplier</Label>
            <SelectField value={form.supplier_id} onChange={(e) => setField('supplier_id', e.target.value)}>
              <option value="">Select Supplier</option>
              {opts?.suppliers.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </SelectField>
          </div>
          <div>
            <Label>Health Status</Label>
            <SelectField value={form.health_status} onChange={(e) => setField('health_status', e.target.value)}>
              <option value="Healthy">Healthy</option>
              <option value="Under Treatment">Under Treatment</option>
              <option value="Quarantine">Quarantine</option>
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
          <div className="sm:col-span-2">
            <Label>Notes</Label>
            <Input value={form.notes} onChange={(e) => setField('notes', e.target.value)} placeholder="Optional notes" />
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
            <Input type="number" step="0.1" min="0.1" required value={form.current_weight_kg} onChange={(e) => setField('current_weight_kg', e.target.value)} placeholder="e.g. 24.5" />
          </div>
          <div>
            <Label>Target Weight (kg)</Label>
            <Input type="number" step="0.1" min="1" value={form.target_weight_kg} onChange={(e) => setField('target_weight_kg', e.target.value)} placeholder="Optional" />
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
          <div className="sm:col-span-2">
            <Label>Notes</Label>
            <Input value={form.notes} onChange={(e) => setField('notes', e.target.value)} placeholder="Vet instructions or notes" />
          </div>
        </div>
      )}

      {action.entity === 'customer' && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          <div>
            <Label>Customer Name *</Label>
            <Input required value={form.name} onChange={(e) => setField('name', e.target.value)} placeholder="Full name" />
          </div>
          <div>
            <Label>Phone</Label>
            <Input value={form.phone} onChange={(e) => setField('phone', e.target.value)} placeholder="+91..." />
          </div>
          <div>
            <Label>WhatsApp Number</Label>
            <Input value={form.whatsapp_number} onChange={(e) => setField('whatsapp_number', e.target.value)} placeholder="+91..." />
          </div>
          <div>
            <Label>Email</Label>
            <Input type="email" value={form.email} onChange={(e) => setField('email', e.target.value)} placeholder="Optional" />
          </div>
          <div className="sm:col-span-2">
            <Label>Address</Label>
            <Input value={form.address} onChange={(e) => setField('address', e.target.value)} placeholder="City / Address" />
          </div>
          <div className="sm:col-span-2">
            <Label>Notes</Label>
            <Input value={form.notes} onChange={(e) => setField('notes', e.target.value)} placeholder="Optional" />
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
          <div>
            <Label>Remind On Date</Label>
            <Input type="date" value={form.remind_on_date} onChange={(e) => setField('remind_on_date', e.target.value)} />
          </div>
          <div className="flex items-end pb-2">
            <label className="flex items-center gap-2 text-xs">
              <input type="checkbox" checked={Boolean(form.send_email)} onChange={(e) => setField('send_email', e.target.checked)} />
              Send Email Notification
            </label>
          </div>
          <div className="sm:col-span-2">
            <Label>Message / Notes</Label>
            <Input value={form.message} onChange={(e) => setField('message', e.target.value)} placeholder="Optional details" />
          </div>
        </div>
      )}

      {errMsg && <div className="text-xs text-destructive">{errMsg}</div>}

      <div className="flex justify-end pt-1">
        <Button type="submit" size="sm" disabled={saving} className="bg-indigo-600 hover:bg-indigo-700 text-white">
          {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
          {saving ? 'Saving...' : 'Save to CRM'}
        </Button>
      </div>
    </form>
  )
}
