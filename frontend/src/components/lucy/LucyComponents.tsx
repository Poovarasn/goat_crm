import React, { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  Maximize2,
  Mic,
  MicOff,
  Plus,
  Send,
  Shuffle,
  Sparkles,
  TrendingUp,
  X,
} from 'lucide-react'
import api from '@/services/api/client'
import { formatINR } from '@/lib/utils'
import { useLucy, type LucyMessage, type LucyQuickEntity } from '@/contexts/LucyContext'
import { LucyQuickAddForm } from '@/components/lucy/LucyQuickAddForm'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'

const QUICK_ADD_ITEMS: { entity: LucyQuickEntity; label: string }[] = [
  { entity: 'purchase', label: '+ Purchase' },
  { entity: 'sale', label: '+ Sale' },
  { entity: 'goat', label: '+ Goat / Sheep' },
  { entity: 'expense', label: '+ Expense' },
  { entity: 'weight', label: '+ Weight' },
  { entity: 'medical', label: '+ Health' },
  { entity: 'cage', label: '+ Cage' },
  { entity: 'season', label: '+ Season' },
  { entity: 'customer', label: '+ Customer' },
  { entity: 'supplier', label: '+ Supplier' },
  { entity: 'reminder', label: '+ Reminder' },
]

const ROUTE_TO_ENTITY: Record<string, { entity: LucyQuickEntity; label: string }> = {
  '/purchases': { entity: 'purchase', label: '+ Purchase' },
  '/sales': { entity: 'sale', label: '+ Sale' },
  '/goats': { entity: 'goat', label: '+ Goat' },
  '/expenses': { entity: 'expense', label: '+ Expense' },
  '/weights': { entity: 'weight', label: '+ Weight' },
  '/health': { entity: 'medical', label: '+ Health' },
  '/cages': { entity: 'cage', label: '+ Cage' },
  '/seasons': { entity: 'season', label: '+ Season' },
  '/customers': { entity: 'customer', label: '+ Customer' },
  '/suppliers': { entity: 'supplier', label: '+ Supplier' },
  '/notifications': { entity: 'reminder', label: '+ Reminder' },
}

export function LucyOrb({ size = 36 }: { size?: number }) {
  return (
    <span
      className="relative inline-flex shrink-0 items-center justify-center rounded-full text-white shadow-[0_6px_18px_rgba(79,70,229,0.28)]"
      style={{
        width: size,
        height: size,
        background: 'linear-gradient(135deg, #A78BFA 0%, #4F46E5 55%, #06B6D4 100%)',
      }}
    >
      <Sparkles style={{ width: Math.round(size * 0.5), height: Math.round(size * 0.5) }} />
    </span>
  )
}

function renderInlineBold(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*)/g)
  return parts.map((part, i) =>
    part.startsWith('**') && part.endsWith('**') ? (
      <strong key={i} className="font-semibold text-foreground">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <React.Fragment key={i}>{part}</React.Fragment>
    ),
  )
}

export function LucyMarkdown({ text }: { text: string }) {
  const lines = text.split('\n')
  return (
    <div className="space-y-1.5 text-sm leading-relaxed text-foreground/90">
      {lines.map((line, i) => {
        const trimmed = line.trim()
        if (!trimmed) return <div key={i} className="h-1" />
        if (trimmed.startsWith('### ')) {
          return (
            <h4 key={i} className="text-sm font-semibold text-foreground pt-0.5">
              {renderInlineBold(trimmed.slice(4))}
            </h4>
          )
        }
        if (trimmed.startsWith('- ')) {
          return (
            <div key={i} className="flex items-start gap-2 pl-1">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500" />
              <span>{renderInlineBold(trimmed.slice(2))}</span>
            </div>
          )
        }
        return <p key={i}>{renderInlineBold(trimmed)}</p>
      })}
    </div>
  )
}

function VoiceInputButton({ onText, disabled }: { onText: (t: string) => void; disabled?: boolean }) {
  const [listening, setListening] = useState(false)
  const recognitionRef = useRef<any>(null)

  const toggle = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
    if (!SpeechRec) {
      return
    }
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop()
      setListening(false)
      return
    }
    const rec = new SpeechRec()
    rec.lang = 'en-US'
    rec.interimResults = false
    rec.maxAlternatives = 1
    rec.onresult = (event: any) => {
      const transcript = event?.results?.[0]?.[0]?.transcript
      if (transcript) onText(transcript)
      setListening(false)
    }
    rec.onerror = () => setListening(false)
    rec.onend = () => setListening(false)
    recognitionRef.current = rec
    setListening(true)
    rec.start()
  }

  const supported =
    typeof window !== 'undefined' &&
    Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition)

  if (!supported) return null

  return (
    <button
      type="button"
      onClick={toggle}
      disabled={disabled}
      title={listening ? 'Stop voice input' : 'Ask by voice (Free browser speech)'}
      className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full transition-colors ${
        listening
          ? 'bg-red-500/15 text-red-600 animate-pulse'
          : 'text-muted-foreground hover:bg-muted hover:text-foreground'
      }`}
    >
      {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
    </button>
  )
}

function LucyMessageCard({
  msg,
  onFollowup,
  onNavigate,
}: {
  msg: LucyMessage
  onFollowup: (q: string) => void
  onNavigate: (route: string) => void
}) {
  if (msg.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-indigo-600 px-3.5 py-2 text-sm text-white shadow-sm">
          {msg.content}
        </div>
      </div>
    )
  }

  return (
    <div className="flex items-start gap-2.5">
      <LucyOrb size={28} />
      <div className="min-w-0 flex-1 space-y-2.5">
        <div className="rounded-2xl rounded-tl-sm border border-border bg-card p-3.5 shadow-sm space-y-3">
          <LucyMarkdown text={msg.content} />

          {msg.metrics && msg.metrics.length > 0 && (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-1">
              {msg.metrics.map((m, idx) => (
                <div
                  key={idx}
                  className={`rounded-lg border px-2.5 py-2 ${
                    m.tone === 'good'
                      ? 'border-emerald-500/30 bg-emerald-500/5'
                      : m.tone === 'warn'
                        ? 'border-amber-500/30 bg-amber-500/5'
                        : 'border-border bg-muted/40'
                  }`}
                >
                  <div className="text-[11px] text-muted-foreground">{m.label}</div>
                  <div className="text-sm font-bold text-foreground mt-0.5">{m.value}</div>
                </div>
              ))}
            </div>
          )}

          {msg.rows && msg.rows.length > 0 && (
            <div className="divide-y divide-border rounded-lg border border-border bg-muted/20">
              {msg.rows.map((r, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => r.route && onNavigate(r.route)}
                  className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs hover:bg-muted/60 transition-colors"
                >
                  <div className="min-w-0">
                    <div className="font-medium text-foreground truncate">{r.title}</div>
                    <div className="text-muted-foreground truncate">{r.subtitle}</div>
                  </div>
                  {r.badge && (
                    <Badge variant="outline" className="shrink-0 text-[11px]">
                      {r.badge}
                    </Badge>
                  )}
                </button>
              ))}
            </div>
          )}

          {msg.draft_action && <LucyQuickAddForm action={msg.draft_action} />}

          {msg.links && msg.links.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {msg.links.map((l, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onNavigate(l.route)}
                  className="inline-flex items-center gap-1 rounded-md bg-indigo-500/10 px-2.5 py-1 text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:bg-indigo-500/20 transition-colors"
                >
                  {l.label}
                  <ArrowRight className="h-3 w-3" />
                </button>
              ))}
            </div>
          )}
        </div>

        {msg.followups && msg.followups.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {msg.followups.map((f, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => onFollowup(f)}
                className="rounded-full border border-border bg-background px-2.5 py-1 text-xs text-muted-foreground hover:border-indigo-400 hover:text-foreground transition-colors"
              >
                {f}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export function LucyChatView({ wide = false }: { wide?: boolean }) {
  const navigate = useNavigate()
  const { messages, sending, error, sendToLucy, openQuickAdd, setPanelOpen } = useLucy()
  const [draft, setDraft] = useState('')
  const [page, setPage] = useState(0)
  const scrollerRef = useRef<HTMLDivElement>(null)

  const { data: home } = useQuery({
    queryKey: ['lucy', 'home'],
    queryFn: async () => (await api.get('/lucy/home')).data,
  })

  useEffect(() => {
    scrollerRef.current?.scrollTo({ top: scrollerRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages.length, sending])

  const submit = (e?: React.FormEvent) => {
    if (e) e.preventDefault()
    if (!draft.trim() || sending) return
    const q = draft
    setDraft('')
    sendToLucy(q)
  }

  const handleNavigate = (route: string) => {
    if (!wide) setPanelOpen(false)
    navigate(route)
  }

  const pool: { icon: string; tint: string; text: string }[] = home?.suggestions || []
  const pages = Math.max(1, Math.ceil(pool.length / 4))
  const shownSuggestions = pool.slice((page % pages) * 4, (page % pages) * 4 + 4)
  const needsToday: any[] = home?.needs_today || []

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div ref={scrollerRef} className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <div className={`mx-auto flex flex-col gap-5 py-4 ${wide ? 'max-w-2xl items-center text-center' : ''}`}>
            <div className={`flex flex-col gap-2 ${wide ? 'items-center' : 'items-start'}`}>
              <LucyOrb size={wide ? 56 : 44} />
              <h2 className="text-xl font-bold tracking-tight">{home?.greeting || 'Hello, Farmer'}</h2>
              <p className="text-xs text-muted-foreground">
                {home?.subtitle || 'Lucy AI · Free Local Farm Intelligence (Zero API Cost)'}
              </p>
            </div>

            {needsToday.length > 0 && (
              <div className="w-full space-y-2 text-left">
                <div className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Needs you today ({needsToday.length})
                </div>
                <div className={`grid gap-2 ${wide ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1'}`}>
                  {needsToday.map((item) => (
                    <button
                      key={item.key}
                      type="button"
                      onClick={() => sendToLucy(item.prompt)}
                      className="rounded-xl border border-border bg-muted/30 p-3 text-left hover:border-indigo-400 hover:bg-muted/60 transition-colors"
                    >
                      <div className="text-xs font-semibold text-foreground">{item.title}</div>
                      <div className="text-[11px] text-muted-foreground mt-0.5">{item.meta}</div>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {shownSuggestions.length > 0 && (
              <div className="w-full space-y-2 text-left">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Try asking Lucy
                  </span>
                  <button
                    type="button"
                    onClick={() => setPage((p) => p + 1)}
                    className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
                  >
                    <Shuffle className="h-3 w-3" /> Shuffle
                  </button>
                </div>
                <div className="flex flex-wrap gap-2">
                  {shownSuggestions.map((s) => (
                    <button
                      key={s.text}
                      type="button"
                      onClick={() => sendToLucy(s.text)}
                      className="rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground hover:border-indigo-400 hover:bg-muted/50 transition-colors text-left"
                    >
                      {s.text}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="w-full space-y-2 text-left">
              <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Quick Add via Lucy
              </span>
              <div className="flex flex-wrap gap-1.5">
                {QUICK_ADD_ITEMS.map((item) => (
                  <button
                    key={item.entity}
                    type="button"
                    onClick={() => openQuickAdd(item.entity, !wide)}
                    className="rounded-lg border border-indigo-500/30 bg-indigo-500/5 px-2.5 py-1.5 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:bg-indigo-500/15 transition-colors"
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className={`mx-auto space-y-4 ${wide ? 'max-w-3xl' : ''}`}>
            {messages.map((m) => (
              <LucyMessageCard key={m.id} msg={m} onFollowup={(q) => sendToLucy(q)} onNavigate={handleNavigate} />
            ))}
            {sending && (
              <div className="flex items-center gap-2.5">
                <LucyOrb size={28} />
                <div className="rounded-2xl border border-border bg-card px-3.5 py-2 text-xs text-muted-foreground">
                  Lucy is analyzing live farm data...
                </div>
              </div>
            )}
            {error && <div className="text-xs text-destructive">{error}</div>}
          </div>
        )}
      </div>

      <form onSubmit={submit} className="border-t border-border bg-card p-3">
        <div className={`mx-auto flex items-center gap-2 rounded-xl border border-border bg-background px-3 py-1.5 focus-within:border-indigo-500 ${wide ? 'max-w-3xl' : ''}`}>
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Ask Lucy about goats, health, sales, dues, cages..."
            className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
          />
          <VoiceInputButton onText={(t) => setDraft(t)} disabled={sending} />
          <Button type="submit" size="sm" disabled={!draft.trim() || sending} className="h-8 px-3 bg-indigo-600 hover:bg-indigo-700 text-white">
            <Send className="h-3.5 w-3.5" />
          </Button>
        </div>
      </form>
    </div>
  )
}

export function LucySidePanel() {
  const navigate = useNavigate()
  const location = useLocation()
  const { panelOpen, setPanelOpen, newChat, openQuickAdd } = useLucy()
  if (!panelOpen) return null
  const pageQuick = ROUTE_TO_ENTITY[location.pathname]

  return (
    <aside className="fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-border bg-background shadow-2xl">
      <div className="flex items-center justify-between border-b border-border px-4 py-3">
        <div className="flex items-center gap-2.5">
          <LucyOrb size={28} />
          <div>
            <div className="text-sm font-semibold leading-none">Lucy AI</div>
            <div className="text-[11px] text-muted-foreground mt-0.5">Free Local Farm Assistant</div>
          </div>
        </div>
        <div className="flex items-center gap-1">
          {pageQuick && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => openQuickAdd(pageQuick.entity, false)}
              className="h-7 text-xs border-indigo-500/30 text-indigo-600 dark:text-indigo-400"
              title={`Quick add ${pageQuick.label}`}
            >
              {pageQuick.label}
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={newChat} title="New chat">
            <Plus className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            title="Open full screen"
            onClick={() => {
              setPanelOpen(false)
              navigate('/lucy')
            }}
          >
            <Maximize2 className="h-4 w-4" />
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setPanelOpen(false)} title="Close">
            <X className="h-4 w-4" />
          </Button>
        </div>
      </div>
      <div className="min-h-0 flex-1">
        <LucyChatView />
      </div>
    </aside>
  )
}

export function LucyDashboardSection() {
  const navigate = useNavigate()
  const { sendToLucy, openQuickAdd } = useLucy()
  const [quickPrompt, setQuickPrompt] = useState('')
  const [page, setPage] = useState(0)

  const { data: home } = useQuery({
    queryKey: ['lucy', 'home'],
    queryFn: async () => (await api.get('/lucy/home')).data,
  })

  const { data: insights } = useQuery({
    queryKey: ['lucy', 'insights'],
    queryFn: async () => (await api.get('/lucy/insights')).data,
  })

  const pool: { icon: string; tint: string; text: string }[] = home?.suggestions || []
  const pages = Math.max(1, Math.ceil(pool.length / 4))
  const shown = pool.slice((page % pages) * 4, (page % pages) * 4 + 4)
  const needsToday: any[] = home?.needs_today || []
  const signals: any[] = insights?.signals || []
  const forecast = insights?.forecast

  const handleAsk = (e: React.FormEvent) => {
    e.preventDefault()
    if (!quickPrompt.trim()) return
    const q = quickPrompt
    setQuickPrompt('')
    sendToLucy(q, true)
  }

  return (
    <section className="space-y-4">
      {/* Lucy AI Hero Banner */}
      <Card className="border-indigo-500/25 bg-gradient-to-br from-indigo-500/5 via-background to-cyan-500/5">
        <CardContent className="p-4 sm:p-5 space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <LucyOrb size={42} />
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-bold tracking-tight">{home?.greeting || 'Welcome'} — Lucy AI</h2>
                  <Badge variant="outline" className="border-indigo-500/30 bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 text-[10px]">
                    Free Local Edition
                  </Badge>
                </div>
                <p className="text-xs text-muted-foreground">
                  Instant farm intelligence, health alerts, and revenue forecasting powered by your live CRM database.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => navigate('/lucy')}>
                <Bot className="h-3.5 w-3.5" /> Open Full Lucy AI
              </Button>
            </div>
          </div>

          <form onSubmit={handleAsk} className="flex items-center gap-2 rounded-xl border border-border bg-background px-3 py-1.5 shadow-sm focus-within:border-indigo-500">
            <Sparkles className="h-4 w-4 shrink-0 text-indigo-500" />
            <input
              value={quickPrompt}
              onChange={(e) => setQuickPrompt(e.target.value)}
              placeholder="Ask Lucy or add records (e.g. 'Add ₹1500 feed expense', 'Add male Boer goat 18 kg', 'Which goats are ready?')..."
              className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground"
            />
            <Button type="submit" size="sm" disabled={!quickPrompt.trim()} className="h-8 bg-indigo-600 hover:bg-indigo-700 text-white">
              Ask Lucy
            </Button>
          </form>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground mr-1">
              Quick Add:
            </span>
            {QUICK_ADD_ITEMS.map((item) => (
              <button
                key={item.entity}
                type="button"
                onClick={() => openQuickAdd(item.entity, true)}
                className="rounded-lg border border-indigo-500/30 bg-indigo-500/5 px-2.5 py-1 text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:bg-indigo-500/15 transition-colors"
              >
                {item.label}
              </button>
            ))}
          </div>

          {shown.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              {shown.map((s) => (
                <button
                  key={s.text}
                  type="button"
                  onClick={() => sendToLucy(s.text, true)}
                  className="rounded-lg border border-border bg-card px-2.5 py-1 text-xs font-medium text-foreground hover:border-indigo-400 hover:bg-muted/50 transition-colors"
                >
                  {s.text}
                </button>
              ))}
              <button
                type="button"
                onClick={() => setPage((p) => p + 1)}
                title="More suggestions"
                className="inline-flex h-7 w-7 items-center justify-center rounded-lg border border-border bg-card text-muted-foreground hover:text-foreground"
              >
                <Shuffle className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          {needsToday.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 pt-1">
              {needsToday.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => sendToLucy(item.prompt, true)}
                  className="rounded-xl border border-border bg-card/80 p-3 text-left hover:border-indigo-400 transition-colors"
                >
                  <div className="text-xs font-semibold text-foreground">{item.title}</div>
                  <div className="text-[11px] text-muted-foreground mt-0.5 truncate">{item.meta}</div>
                </button>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Lucy AI Intelligence Cards (matching arches-crm ai-cards) */}
      {insights && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <Activity className="h-4 w-4 text-indigo-500" />
                Farm Health &amp; Risk Score
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-baseline justify-between">
                <span className="text-3xl font-bold">{insights.health_score}/100</span>
                <Badge variant={insights.health_score >= 75 ? 'default' : 'destructive'}>
                  {insights.health_label}
                </Badge>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full transition-all"
                  style={{
                    width: `${insights.health_score}%`,
                    background: insights.health_score >= 75 ? '#16A34A' : '#EA580C',
                  }}
                />
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs text-muted-foreground pt-1">
                <div>Cage Occupancy: <strong className="text-foreground">{insights.metrics.cage_occupancy_pct}%</strong></div>
                <div>Mortality: <strong className="text-foreground">{insights.metrics.mortality_rate_pct}%</strong></div>
                <div>Under Treatment: <strong className="text-foreground">{insights.metrics.under_treatment}</strong></div>
                <div>Overdue Meds: <strong className="text-foreground">{insights.metrics.overdue_meds}</strong></div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-500" />
                Lucy Attention Feed
              </CardTitle>
            </CardHeader>
            <CardContent>
              {signals.length === 0 ? (
                <div className="flex items-center gap-2 text-xs text-muted-foreground py-4">
                  <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                  All farm operations look healthy today.
                </div>
              ) : (
                <ul className="divide-y divide-border">
                  {signals.slice(0, 4).map((sig, idx) => (
                    <li key={idx} className="py-2 first:pt-0 last:pb-0">
                      <button
                        type="button"
                        onClick={() => navigate(sig.route)}
                        className="w-full text-left group"
                      >
                        <div className="text-xs font-semibold text-foreground group-hover:text-indigo-500 transition-colors">
                          {sig.title}
                        </div>
                        <div className="text-[11px] text-muted-foreground truncate">{sig.detail}</div>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-emerald-500" />
                Free Revenue &amp; Stock Forecast
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              <div className="flex justify-between py-1 border-b border-border">
                <span className="text-muted-foreground">Avg Monthly Revenue</span>
                <span className="font-semibold">{formatINR(forecast?.avg_monthly_revenue ?? 0)}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-border">
                <span className="text-muted-foreground">Projected Next Month</span>
                <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                  {formatINR(forecast?.projected_next_month_revenue ?? 0)}
                </span>
              </div>
              <div className="flex justify-between py-1 border-b border-border">
                <span className="text-muted-foreground">Ready-for-Sale Stock Value</span>
                <span className="font-semibold">{formatINR(forecast?.potential_ready_stock_value ?? 0)}</span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-muted-foreground">Pending Customer Dues</span>
                <span className="font-semibold text-amber-600 dark:text-amber-400">
                  {formatINR(forecast?.outstanding_dues ?? 0)}
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </section>
  )
}
