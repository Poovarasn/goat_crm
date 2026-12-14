import { useRef, useState } from 'react'
import { Mic, MicOff } from 'lucide-react'
import type { LucyQuickEntity } from '@/contexts/LucyContext'

export function isSpeechSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition)
  )
}

export function VoiceMicButton({
  onTranscript,
  disabled,
  label,
  className = '',
}: {
  onTranscript: (text: string) => void
  disabled?: boolean
  label?: string
  className?: string
}) {
  const [listening, setListening] = useState(false)
  const recRef = useRef<any>(null)

  if (!isSpeechSupported()) return null

  const toggle = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    if (!SpeechRec) return
    if (listening && recRef.current) {
      recRef.current.stop()
      setListening(false)
      return
    }
    const rec = new SpeechRec()
    rec.lang = 'en-IN'
    rec.interimResults = false
    rec.maxAlternatives = 1
    rec.onresult = (event: any) => {
      const transcript = event?.results?.[0]?.[0]?.transcript?.trim()
      if (transcript) onTranscript(transcript)
      setListening(false)
    }
    rec.onerror = () => setListening(false)
    rec.onend = () => setListening(false)
    recRef.current = rec
    setListening(true)
    rec.start()
  }

  return (
    <button
      type="button"
      onClick={toggle}
      disabled={disabled}
      title={listening ? 'Stop listening' : label || 'Speak to fill (Free browser mic)'}
      className={`inline-flex items-center justify-center gap-1.5 rounded-full transition-colors ${
        listening
          ? 'bg-red-500/15 text-red-600 animate-pulse'
          : 'text-muted-foreground hover:bg-muted hover:text-foreground'
      } ${label ? 'px-2.5 h-7 text-xs font-medium' : 'h-8 w-8 shrink-0'} ${className}`}
    >
      {listening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
      {label && <span>{listening ? 'Listening...' : label}</span>}
    </button>
  )
}

const KNOWN_BREEDS = [
  'Boer',
  'Sirohi',
  'Jamunapari',
  'Beetal',
  'Barbari',
  'Osmanabadi',
  'Black Bengal',
  'Tellicherry',
  'Kanni',
  'Salem Black',
  'Madras Red',
  'Mecheri',
]

export function parseVoiceToFormFields(
  entity: LucyQuickEntity,
  transcript: string,
  currentForm: Record<string, any>,
): Record<string, any> {
  const q = transcript.trim()
  const ql = q.toLowerCase()
  const patch: Record<string, any> = {}

  // Date helpers
  const today = new Date()
  if (/\btoday\b/.test(ql)) {
    const d = today.toISOString().slice(0, 10)
    if ('purchase_date' in currentForm) patch.purchase_date = d
    if ('sale_date' in currentForm) patch.sale_date = d
    if ('expense_date' in currentForm) patch.expense_date = d
    if ('measurement_date' in currentForm) patch.measurement_date = d
    if ('administered_date' in currentForm) patch.administered_date = d
    if ('due_date' in currentForm) patch.due_date = d
  } else if (/\byesterday\b/.test(ql)) {
    const y = new Date(today.getTime() - 86_400_000).toISOString().slice(0, 10)
    if ('purchase_date' in currentForm) patch.purchase_date = y
    if ('sale_date' in currentForm) patch.sale_date = y
    if ('expense_date' in currentForm) patch.expense_date = y
    if ('measurement_date' in currentForm) patch.measurement_date = y
  } else if (/\btomorrow\b/.test(ql)) {
    const t = new Date(today.getTime() + 86_400_000).toISOString().slice(0, 10)
    if ('due_date' in currentForm) patch.due_date = t
    if ('next_due_date' in currentForm) patch.next_due_date = t
  }

  // Common extractions
  const wtMatch = ql.match(/(\d+(?:\.\d{1,2})?)\s*(?:kg|kilo|kilograms?)\b/)
  const moneyMatch = ql.match(/(?:₹|rs\.?|inr|rupees?)\s*(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:₹|rs\.?|inr|rupees?)/)
  const amountVal = moneyMatch ? Number(moneyMatch[1] || moneyMatch[2]) : null
  const qtyMatch = ql.match(/\b(\d{1,4})\s*(?:goats?|sheep|kids?|animals?|nos?|pieces?)\b/)
  const phoneMatch = q.match(/(\+?\d[\d\-\s]{8,14}\d)/)
  const emailMatch = q.match(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/)
  const nameMatch = q.match(/\b(?:name|called|supplier|customer|vendor)\s+(?:is\s+)?([A-Za-z][A-Za-z\s]{1,35}?)(?=\s+(?:phone|mobile|email|address|city|from|at|\d)|$)/i)

  const breedFound = KNOWN_BREEDS.find((b) => ql.includes(b.toLowerCase()))
  const paymentMethod = /\b(upi|gpay|phonepe|paytm)\b/.test(ql)
    ? 'UPI'
    : /\b(bank|neft|imps|rtgs|transfer)\b/.test(ql)
      ? 'Bank Transfer'
      : /\bcard\b/.test(ql)
        ? 'Card'
        : /\bcash\b/.test(ql)
          ? 'Cash'
          : null

  if (entity === 'purchase') {
    if (/\bsheep\b/.test(ql)) patch.species = 'Sheep'
    if (/\bgoat\b/.test(ql)) patch.species = 'Goat'
    if (breedFound) patch.breed = breedFound
    if (qtyMatch) patch.goat_quantity = Number(qtyMatch[1])
    if (wtMatch) patch.avg_weight_kg = Number(wtMatch[1])
    if (amountVal !== null) patch.unit_price = amountVal
    const paidMatch = ql.match(/paid\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)/)
    if (paidMatch) patch.amount_paid = Number(paidMatch[1])
    if (paymentMethod) patch.payment_method = paymentMethod
    if (nameMatch) patch.supplier_name = nameMatch[1].trim()
  } else if (entity === 'sale') {
    if (amountVal !== null) patch.unit_price = amountVal
    const advMatch = ql.match(/advance\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d{1,2})?)/)
    if (advMatch) patch.advance_received = Number(advMatch[1])
    if (paymentMethod) patch.payment_method = paymentMethod
    if (nameMatch) patch.customer_name = nameMatch[1].trim()
    if (/\bper\s*kg\b/.test(ql)) patch.pricing_method = 'per_kg'
    else if (/\bper\s*cage\b/.test(ql)) patch.pricing_method = 'per_cage'
  } else if (entity === 'goat') {
    if (/\bsheep\b/.test(ql)) patch.species = 'Sheep'
    if (/\bgoat\b/.test(ql)) patch.species = 'Goat'
    if (breedFound) patch.breed = breedFound
    if (/\b(female|doe|ewe)\b/.test(ql)) patch.gender = 'Female'
    else if (/\b(male|buck|ram)\b/.test(ql)) patch.gender = 'Male'
    if (/\bbreed/.test(ql)) patch.purpose = 'Breeding'
    if (/\bmature\b/.test(ql)) patch.age_group = 'Mature'
    else if (/\bkid|lamb\b/.test(ql)) patch.age_group = 'Kid'
    if (wtMatch) patch.initial_weight_kg = Number(wtMatch[1])
    if (amountVal !== null) patch.purchase_price = amountVal
    if (nameMatch) patch.name = nameMatch[1].trim()
  } else if (entity === 'expense') {
    if (amountVal !== null) {
      patch.amount = amountVal
    } else {
      const bareNum = ql.match(/\b(\d+(?:\.\d{1,2})?)\b/)
      if (bareNum) patch.amount = Number(bareNum[1])
    }
    if (/\bfeed|hay|fodder|grain\b/.test(ql)) patch.category = 'Feed expenses'
    else if (/\bvaccin/.test(ql)) patch.category = 'Vaccination expenses'
    else if (/\bdeworm/.test(ql)) patch.category = 'Deworming expenses'
    else if (/\bliver/.test(ql)) patch.category = 'Liver tonic expenses'
    else if (/\bvet|doctor|medical|medicine\b/.test(ql)) patch.category = 'Veterinary expenses'
    else if (/\btransport|diesel|fuel\b/.test(ql)) patch.category = 'Transport'
    else if (/\blabor|labour|salary|wage\b/.test(ql)) patch.category = 'Labor'
    if (paymentMethod) patch.payment_method = paymentMethod
    patch.description = q
  } else if (entity === 'weight') {
    if (wtMatch) {
      patch.current_weight_kg = Number(wtMatch[1])
    } else {
      const bareNum = ql.match(/\b(\d+(?:\.\d{1,2})?)\b/)
      if (bareNum) patch.current_weight_kg = Number(bareNum[1])
    }
    patch.notes = q
  } else if (entity === 'medical') {
    if (amountVal !== null) patch.cost = amountVal
    if (/\bcompleted|done|given\b/.test(ql)) patch.status = 'Completed'
    if (/\bppr\b/.test(ql)) patch.medicine_name = 'PPR Vaccine'
    else if (/\bfmd\b/.test(ql)) patch.medicine_name = 'FMD Vaccine'
    else if (/\bdeworm/.test(ql)) patch.medicine_name = 'Deworming Dose'
    else if (!currentForm.medicine_name) patch.medicine_name = q.slice(0, 60)
    const doseMatch = ql.match(/(\d+(?:\.\d+)?\s*(?:ml|mg|cc|tabs?))\b/)
    if (doseMatch) patch.dosage = doseMatch[1]
  } else if (entity === 'cage') {
    const capMatch = ql.match(/(?:capacity|cap|max)\s*(\d{1,4})|\b(\d{1,4})\b/)
    if (capMatch) patch.max_capacity = Number(capMatch[1] || capMatch[2])
    const codeMatch = q.match(/\b([A-Za-z]-?\d{1,4})\b/)
    if (codeMatch) patch.cage_number = codeMatch[1].toUpperCase()
    if (nameMatch) patch.name = nameMatch[1].trim()
    else if (!currentForm.name) patch.name = q.slice(0, 60)
  } else if (entity === 'season') {
    if (wtMatch) patch.target_weight_kg = Number(wtMatch[1])
    if (nameMatch) patch.name = nameMatch[1].trim()
    else if (!currentForm.name) patch.name = q.slice(0, 60)
  } else if (entity === 'customer' || entity === 'supplier') {
    if (phoneMatch) patch.phone = phoneMatch[1].replace(/\s+/g, '')
    if (emailMatch) patch.email = emailMatch[0]
    if (nameMatch) patch.name = nameMatch[1].trim()
    else if (!currentForm.name) {
      const cleaned = q
        .replace(/(\+?\d[\d\-\s]{8,14}\d)/g, '')
        .replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, '')
        .trim()
      if (cleaned) patch.name = cleaned.slice(0, 60)
    }
  } else if (entity === 'reminder') {
    patch.title = q.slice(0, 120)
    if (/\bmedical|vaccin|deworm\b/.test(ql)) patch.reminder_type = 'medical'
    else if (/\bpay|due|invoice\b/.test(ql)) patch.reminder_type = 'payment'
    else if (/\bbreed|pregnan|kid\b/.test(ql)) patch.reminder_type = 'breeding'
  }

  return patch
}
