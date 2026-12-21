import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { DatabaseBackup, Download, RotateCcw, TriangleAlert, Upload } from 'lucide-react'
import api from '@/services/api/client'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { ConfirmDialog } from '@/components/ui/confirm-dialog'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input, Label } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

export function BackupPage() {
  const qc = useQueryClient()
  const [restoreTarget, setRestoreTarget] = useState<string | null>(null)
  const [resetOpen, setResetOpen] = useState(false)
  const [resetText, setResetText] = useState('')
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const { data: backups = [] } = useQuery<any[]>({
    queryKey: ['backups'],
    queryFn: async () => (await api.get('/backup/list')).data,
  })

  const createMut = useMutation({
    mutationFn: async () => (await api.post('/backup/create')).data,
    onSuccess: (res) => {
      setErrorMsg(null)
      setFeedback(res.message)
      qc.invalidateQueries({ queryKey: ['backups'] })
    },
  })

  const restoreMut = useMutation({
    mutationFn: async (fileName: string) => (await api.post(`/backup/restore/${encodeURIComponent(fileName)}`)).data,
    onSuccess: (res) => {
      setRestoreTarget(null)
      setErrorMsg(null)
      setFeedback(res.message)
      qc.invalidateQueries()
    },
    onError: (err: any) => {
      setRestoreTarget(null)
      setErrorMsg(err.response?.data?.detail || 'Restore failed.')
    },
  })

  const closeReset = () => {
    setResetOpen(false)
    setResetText('')
  }

  const resetMut = useMutation({
    mutationFn: async () => (await api.post('/backup/factory-reset', { confirmation: resetText })).data,
    onSuccess: (res) => {
      closeReset()
      setErrorMsg(null)
      setFeedback(res.message)
      qc.resetQueries()
    },
    onError: (err: any) => {
      closeReset()
      setFeedback(null)
      setErrorMsg(err.response?.data?.detail || 'Could not confirm the factory reset. Reload the page to check your data.')
    },
  })

  const downloadBackup = async (fileName: string) => {
    const res = await api.get(`/backup/download/${encodeURIComponent(fileName)}`, { responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = fileName
    a.click()
    URL.revokeObjectURL(url)
  }

  const uploadRestore = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    try {
      const res = await api.post('/backup/restore-upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      setFeedback(res.data.message)
      setErrorMsg(null)
      qc.invalidateQueries()
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Uploaded restore failed.')
    }
    e.target.value = ''
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Database Backup &amp; Restore</h1>
          <p className="text-sm text-muted-foreground">
            Automatic daily SQLite backups plus instant manual snapshot, download, and safe restore
          </p>
        </div>
        <div className="flex gap-2">
          <label className="inline-flex items-center gap-1.5 px-3 py-2 rounded-md border bg-card text-sm cursor-pointer hover:bg-accent">
            <Upload className="h-4 w-4" /> Restore from .db File
            <input type="file" accept=".db" className="hidden" onChange={uploadRestore} />
          </label>
          <Button onClick={() => createMut.mutate()} disabled={createMut.isPending}>
            <DatabaseBackup className="h-4 w-4" /> Create Manual Backup
          </Button>
        </div>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}

      <Card>
        <CardHeader>
          <CardTitle>Local Backup Snapshots</CardTitle>
          <CardDescription>Stored locally in the project's backups folder. Restoring automatically creates a pre-restore snapshot first.</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Backup File</TableHead>
                <TableHead>Type</TableHead>
                <TableHead>Size</TableHead>
                <TableHead>Created</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {backups.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="text-center py-8 text-muted-foreground">
                    No backups created yet. Click "Create Manual Backup" to create your first snapshot.
                  </TableCell>
                </TableRow>
              ) : (
                backups.map((b) => (
                  <TableRow key={b.file_name}>
                    <TableCell className="font-mono text-xs">{b.file_name}</TableCell>
                    <TableCell>
                      <Badge variant="outline" className="capitalize">
                        {b.backup_type.replace('_', ' ')}
                      </Badge>
                    </TableCell>
                    <TableCell>{(b.size_bytes / 1024).toFixed(1)} KB</TableCell>
                    <TableCell className="text-xs">{new Date(b.created_at * 1000).toLocaleString()}</TableCell>
                    <TableCell className="text-right space-x-1">
                      <Button variant="ghost" size="sm" onClick={() => downloadBackup(b.file_name)}>
                        <Download className="h-4 w-4" /> Download
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => setRestoreTarget(b.file_name)}>
                        <RotateCcw className="h-4 w-4" /> Restore
                      </Button>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Card className="border-destructive/40">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-destructive">
            <TriangleAlert className="h-5 w-5" /> Factory Reset
          </CardTitle>
          <CardDescription>
            Saves a full backup first, then deletes all farm data. User accounts and existing backups are kept.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button variant="destructive" onClick={() => setResetOpen(true)}>
            Factory Reset
          </Button>
        </CardContent>
      </Card>

      <Dialog open={resetOpen} onOpenChange={(o) => !o && !resetMut.isPending && closeReset()}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Delete all farm data?</DialogTitle>
          </DialogHeader>
          <form
            className="space-y-4 text-sm"
            onSubmit={(e) => {
              e.preventDefault()
              if (resetText === 'RESET' && !resetMut.isPending) resetMut.mutate()
            }}
          >
            <p>
              <strong>Deleted:</strong> goats, cages, seasons, purchases, sales, invoices, expenses, health records,
              customers, suppliers, reminders, Lucy chats, activity logs, and uploaded photos and files.
            </p>
            <p>
              <strong>Set back to default:</strong> farm profile, prices, and all settings. Google, Facebook, Instagram
              and WhatsApp must be connected again.
            </p>
            <p>
              <strong>Kept:</strong> all user accounts and passwords, and all backups. If the backup fails, nothing is
              deleted.
            </p>
            <div className="space-y-2">
              <Label htmlFor="reset-confirm">Type RESET to confirm</Label>
              <Input
                id="reset-confirm"
                value={resetText}
                onChange={(e) => setResetText(e.target.value)}
                autoComplete="off"
                disabled={resetMut.isPending}
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={closeReset} disabled={resetMut.isPending}>
                Cancel
              </Button>
              <Button type="submit" variant="destructive" disabled={resetText !== 'RESET' || resetMut.isPending}>
                {resetMut.isPending ? 'Backing up and deleting...' : 'Back Up and Delete All Data'}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={restoreTarget !== null}
        onOpenChange={(o) => !o && setRestoreTarget(null)}
        title={`Restore database from ${restoreTarget}?`}
        description="A pre-restore snapshot of your current database will be saved automatically before restoring."
        confirmLabel="Restore Database"
        loading={restoreMut.isPending}
        onConfirm={() => restoreTarget && restoreMut.mutate(restoreTarget)}
      />
    </div>
  )
}
