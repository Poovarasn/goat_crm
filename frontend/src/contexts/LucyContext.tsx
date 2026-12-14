import React, { createContext, useCallback, useContext, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import api from '@/services/api/client'

export interface LucyMetric {
  label: string
  value: string
  tone?: 'default' | 'good' | 'warn'
}

export interface LucyRow {
  title: string
  subtitle: string
  badge?: string
  route?: string
}

export interface LucyLink {
  label: string
  route: string
}

export type LucyQuickEntity =
  | 'purchase'
  | 'sale'
  | 'goat'
  | 'expense'
  | 'weight'
  | 'medical'
  | 'cage'
  | 'season'
  | 'customer'
  | 'supplier'
  | 'reminder'

export interface LucyDraftAction {
  entity: LucyQuickEntity
  title: string
  prefill?: Record<string, any>
}

export interface LucyMessage {
  id: number | string
  role: 'user' | 'lucy'
  content: string
  metrics?: LucyMetric[]
  rows?: LucyRow[]
  followups?: string[]
  links?: LucyLink[]
  draft_action?: LucyDraftAction | null
  created_at?: string
}

interface LucyContextValue {
  panelOpen: boolean
  setPanelOpen: (open: boolean) => void
  conversationId: number | null
  messages: LucyMessage[]
  sending: boolean
  error: string | null
  sendToLucy: (text: string, openPanel?: boolean) => Promise<void>
  openQuickAdd: (entity: LucyQuickEntity, openPanel?: boolean) => void
  loadConversation: (id: number) => Promise<void>
  newChat: () => void
}

const LucyContext = createContext<LucyContextValue | undefined>(undefined)

export function LucyProvider({ children }: { children: React.ReactNode }) {
  const qc = useQueryClient()
  const [panelOpen, setPanelOpen] = useState(false)
  const [conversationId, setConversationId] = useState<number | null>(null)
  const [messages, setMessages] = useState<LucyMessage[]>([])
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const newChat = useCallback(() => {
    setConversationId(null)
    setMessages([])
    setError(null)
  }, [])

  const loadConversation = useCallback(async (id: number) => {
    setError(null)
    try {
      const res = await api.get(`/lucy/conversations/${id}`)
      setConversationId(res.data.id)
      setMessages(res.data.messages || [])
    } catch {
      setError('Could not load conversation.')
    }
  }, [])

  const sendToLucy = useCallback(
    async (text: string, openPanel = false) => {
      const clean = text.trim()
      if (!clean || sending) return
      if (openPanel) setPanelOpen(true)
      setError(null)
      const tempId = `u-${Date.now()}`
      setMessages((prev) => [...prev, { id: tempId, role: 'user', content: clean }])
      setSending(true)
      try {
        const res = await api.post('/lucy/chat', {
          message: clean,
          conversation_id: conversationId,
        })
        setConversationId(res.data.conversation_id)
        setMessages((prev) => [...prev, res.data.message])
        qc.invalidateQueries({ queryKey: ['lucy', 'conversations'] })
      } catch {
        setError('Lucy could not process that request. Please try again.')
      } finally {
        setSending(false)
      }
    },
    [conversationId, qc, sending],
  )

  const openQuickAdd = useCallback((entity: LucyQuickEntity, openPanel = true) => {
    const titles: Record<LucyQuickEntity, string> = {
      purchase: 'Add Purchase',
      sale: 'Add New Sale',
      goat: 'Add New Goat / Sheep',
      expense: 'Add New Expense',
      weight: 'Log Weight Record',
      medical: 'Add Health / Vaccination Record',
      cage: 'Add New Cage',
      season: 'Add New Season',
      customer: 'Add New Customer',
      supplier: 'Add New Supplier',
      reminder: 'Create Farm Reminder',
    }
    if (openPanel) setPanelOpen(true)
    setError(null)
    setMessages((prev) => [
      ...prev,
      {
        id: `qa-${Date.now()}`,
        role: 'lucy',
        content: `Fill in the **${titles[entity]}** fields below and click **Save** to add it directly to your CRM.`,
        draft_action: {
          entity,
          title: titles[entity],
          prefill: {},
        },
      },
    ])
  }, [])

  return (
    <LucyContext.Provider
      value={{
        panelOpen,
        setPanelOpen,
        conversationId,
        messages,
        sending,
        error,
        sendToLucy,
        openQuickAdd,
        loadConversation,
        newChat,
      }}
    >
      {children}
    </LucyContext.Provider>
  )
}

export function useLucy() {
  const ctx = useContext(LucyContext)
  if (!ctx) throw new Error('useLucy must be used inside LucyProvider')
  return ctx
}
