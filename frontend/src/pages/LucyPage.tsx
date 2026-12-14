import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { PanelLeft, Pin, Plus, Search, Trash2 } from 'lucide-react'
import api from '@/services/api/client'
import { useLucy } from '@/contexts/LucyContext'
import { LucyChatView, LucyOrb } from '@/components/lucy/LucyComponents'
import { Button } from '@/components/ui/button'

interface ConvItem {
  id: number
  title: string | null
  chat_type: string
  pinned_at: string | null
  last_message_at: string | null
}

function groupLabel(c: ConvItem): 'Pinned' | 'Today' | 'Yesterday' | 'Older' {
  if (c.pinned_at) return 'Pinned'
  if (!c.last_message_at) return 'Older'
  const day = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const diff = Math.round((day(new Date()) - day(new Date(c.last_message_at))) / 86_400_000)
  if (diff <= 0) return 'Today'
  if (diff === 1) return 'Yesterday'
  return 'Older'
}

export function LucyPage() {
  const qc = useQueryClient()
  const { conversationId, loadConversation, newChat } = useLucy()
  const [search, setSearch] = useState('')
  const [railOpen, setRailOpen] = useState(true)

  const { data: conversations = [], isLoading } = useQuery<ConvItem[]>({
    queryKey: ['lucy', 'conversations', search],
    queryFn: async () => (await api.get('/lucy/conversations', { params: { q: search || undefined } })).data,
  })

  const togglePin = useMutation({
    mutationFn: async (c: ConvItem) => api.patch(`/lucy/conversations/${c.id}`, { pinned: !c.pinned_at }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['lucy', 'conversations'] }),
  })

  const deleteConv = useMutation({
    mutationFn: async (id: number) => api.delete(`/lucy/conversations/${id}`),
    onSuccess: (_data, id) => {
      if (id === conversationId) newChat()
      qc.invalidateQueries({ queryKey: ['lucy', 'conversations'] })
    },
  })

  const groups: ('Pinned' | 'Today' | 'Yesterday' | 'Older')[] = ['Pinned', 'Today', 'Yesterday', 'Older']

  return (
    <div className="flex h-[calc(100vh-7rem)] overflow-hidden rounded-xl border border-border bg-card shadow-sm">
      {railOpen && (
        <aside className="flex w-68 shrink-0 flex-col border-r border-border bg-muted/20">
          <div className="flex items-center gap-2 p-3 border-b border-border">
            <Button onClick={newChat} className="flex-1 bg-indigo-600 hover:bg-indigo-700 text-white" size="sm">
              <Plus className="h-4 w-4" /> New Chat
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setRailOpen(false)} title="Hide history">
              <PanelLeft className="h-4 w-4" />
            </Button>
          </div>

          <div className="p-2.5">
            <div className="relative">
              <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search chats..."
                className="h-8 w-full rounded-lg border border-border bg-background pl-8 pr-2.5 text-xs outline-none focus:border-indigo-500"
              />
            </div>
          </div>

          <div className="flex-1 overflow-y-auto px-2 pb-3 space-y-3">
            {isLoading && <div className="px-2 text-xs text-muted-foreground">Loading chats...</div>}
            {!isLoading && conversations.length === 0 && (
              <div className="px-2 py-6 text-center text-xs text-muted-foreground">
                No conversations yet. Ask Lucy a question to start!
              </div>
            )}
            {groups.map((grp) => {
              const items = conversations.filter((c) => groupLabel(c) === grp)
              if (!items.length) return null
              return (
                <div key={grp} className="space-y-1">
                  <div className="px-2 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                    {grp}
                  </div>
                  {items.map((c) => (
                    <div
                      key={c.id}
                      className={`group flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs transition-colors ${
                        c.id === conversationId
                          ? 'bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 font-semibold'
                          : 'hover:bg-muted text-foreground'
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => loadConversation(c.id)}
                        className="min-w-0 flex-1 truncate text-left"
                        title={c.title || 'Untitled chat'}
                      >
                        {c.title || 'Untitled chat'}
                      </button>
                      <button
                        type="button"
                        onClick={() => togglePin.mutate(c)}
                        title={c.pinned_at ? 'Unpin' : 'Pin'}
                        className={`p-1 rounded hover:bg-background ${
                          c.pinned_at ? 'text-indigo-500' : 'opacity-0 group-hover:opacity-100 text-muted-foreground'
                        }`}
                      >
                        <Pin className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteConv.mutate(c.id)}
                        title="Delete"
                        className="p-1 rounded opacity-0 group-hover:opacity-100 text-muted-foreground hover:text-destructive hover:bg-background"
                      >
                        <Trash2 className="h-3 w-3" />
                      </button>
                    </div>
                  ))}
                </div>
              )
            })}
          </div>
        </aside>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center justify-between border-b border-border px-4 py-2.5">
          <div className="flex items-center gap-2.5">
            {!railOpen && (
              <Button variant="ghost" size="sm" onClick={() => setRailOpen(true)} title="Show history">
                <PanelLeft className="h-4 w-4" />
              </Button>
            )}
            <LucyOrb size={28} />
            <div>
              <h1 className="text-sm font-bold leading-none">Lucy AI — Goat Farm Assistant</h1>
              <p className="text-[11px] text-muted-foreground mt-0.5">
                100% Free Local Intelligence · Live SQLite Analytics &amp; Forecasting
              </p>
            </div>
          </div>
        </div>
        <div className="min-h-0 flex-1">
          <LucyChatView wide />
        </div>
      </div>
    </div>
  )
}
