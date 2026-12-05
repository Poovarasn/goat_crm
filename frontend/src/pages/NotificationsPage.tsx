import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Bell, CheckCheck, Play } from 'lucide-react'
import api from '@/services/api/client'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

export function NotificationsPage() {
  const qc = useQueryClient()

  const { data: notifData } = useQuery({
    queryKey: ['notifications-all'],
    queryFn: async () => (await api.get('/notifications')).data,
  })
  const { data: reminders = [] } = useQuery<any[]>({
    queryKey: ['reminders'],
    queryFn: async () => (await api.get('/reminders')).data,
  })
  const { data: emailLogs = [] } = useQuery<any[]>({
    queryKey: ['email-logs'],
    queryFn: async () => (await api.get('/notifications/email-logs')).data,
  })

  const sweepMut = useMutation({
    mutationFn: async () => (await api.post('/reminders/run-sweep')).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['notifications-all'] })
      qc.invalidateQueries({ queryKey: ['notifications-unread'] })
      qc.invalidateQueries({ queryKey: ['reminders'] })
      qc.invalidateQueries({ queryKey: ['email-logs'] })
    },
  })

  const markAllRead = async () => {
    await api.put('/notifications/read-all')
    qc.invalidateQueries({ queryKey: ['notifications-all'] })
    qc.invalidateQueries({ queryKey: ['notifications-unread'] })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Notifications &amp; Reminder Engine</h1>
          <p className="text-sm text-muted-foreground">
            Background reminders run automatically while the local Goat Farm CRM application is running
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => sweepMut.mutate()} disabled={sweepMut.isPending}>
            <Play className="h-4 w-4" /> Run Reminder Check Now
          </Button>
          <Button variant="secondary" onClick={markAllRead}>
            <CheckCheck className="h-4 w-4" /> Mark All Read
          </Button>
        </div>
      </div>

      <Tabs defaultValue="notifications">
        <TabsList>
          <TabsTrigger value="notifications">In-App Notifications ({notifData?.unread_count ?? 0} unread)</TabsTrigger>
          <TabsTrigger value="reminders">Scheduled Reminders ({reminders.length})</TabsTrigger>
          <TabsTrigger value="emails">Gmail Delivery Logs ({emailLogs.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="notifications" className="space-y-2">
          {(notifData?.items || []).length === 0 ? (
            <Card>
              <CardContent className="p-8 text-center text-muted-foreground">
                <Bell className="h-8 w-8 mx-auto mb-2 opacity-50" />
                No notifications yet. Click "Run Reminder Check Now" to evaluate due vaccinations, payments, and maturity dates.
              </CardContent>
            </Card>
          ) : (
            (notifData?.items || []).map((n: any) => (
              <Card key={n.id} className={!n.is_read ? 'border-primary/40 bg-primary/5' : ''}>
                <CardContent className="p-4 flex items-start justify-between gap-4">
                  <div>
                    <div className="font-semibold text-sm">{n.title}</div>
                    <div className="text-xs text-muted-foreground mt-1">{n.message}</div>
                  </div>
                  <Badge variant={n.severity === 'critical' ? 'destructive' : n.severity === 'warning' ? 'warning' : 'secondary'}>
                    {n.category}
                  </Badge>
                </CardContent>
              </Card>
            ))
          )}
        </TabsContent>

        <TabsContent value="reminders">
          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Title</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Remind On</TableHead>
                    <TableHead>Due Date</TableHead>
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {reminders.map((r) => (
                    <TableRow key={r.id}>
                      <TableCell className="font-medium">{r.title}</TableCell>
                      <TableCell className="capitalize">{r.reminder_type}</TableCell>
                      <TableCell>{r.remind_on_date}</TableCell>
                      <TableCell>{r.due_date}</TableCell>
                      <TableCell>
                        <Badge variant={r.status === 'Sent' ? 'success' : 'warning'}>{r.status}</Badge>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="emails">
          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Sent At</TableHead>
                    <TableHead>Recipient</TableHead>
                    <TableHead>Subject</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Note</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {emailLogs.map((e) => (
                    <TableRow key={e.id}>
                      <TableCell className="text-xs">{e.sent_at?.slice(0, 16)}</TableCell>
                      <TableCell>{e.recipient_email}</TableCell>
                      <TableCell>{e.subject}</TableCell>
                      <TableCell>
                        <Badge variant={e.status === 'Sent' ? 'success' : e.status === 'Failed' ? 'destructive' : 'secondary'}>
                          {e.status}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground">{e.error_message || 'Delivered'}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
