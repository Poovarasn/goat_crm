import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ExternalLink, Send, Upload } from 'lucide-react'
import api from '@/services/api/client'
import { useAuth } from '@/contexts/AuthContext'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input, Label, Textarea } from '@/components/ui/input'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'

export function SocialMediaPage() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const [feedback, setFeedback] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [waLink, setWaLink] = useState<string | null>(null)

  const [postForm, setPostForm] = useState({
    title: '',
    caption: '',
    description: '',
    hashtags: '#GoatFarming #HealthyGoats #Livestock',
    media_paths: [] as string[],
    post_facebook: true,
    post_instagram: false,
    share_whatsapp: false,
    whatsapp_recipient_phone: '',
    publish_now: true,
    scheduled_at: '',
  })

  const [connForm, setConnForm] = useState({
    platform: 'facebook',
    access_token: '',
    page_id: '',
    ig_user_id: '',
    phone_number_id: '',
  })

  const { data: accounts = [] } = useQuery<any[]>({
    queryKey: ['social-accounts'],
    queryFn: async () => (await api.get('/social-media/accounts')).data,
  })
  const { data: posts = [] } = useQuery<any[]>({
    queryKey: ['social-posts'],
    queryFn: async () => (await api.get('/social-media/posts')).data,
  })

  const publishMut = useMutation({
    mutationFn: async () =>
      (
        await api.post('/social-media/posts', {
          ...postForm,
          scheduled_at: postForm.publish_now || !postForm.scheduled_at ? null : postForm.scheduled_at,
        })
      ).data,
    onSuccess: (res) => {
      setErrorMsg(res.error_message || null)
      setFeedback(`Post status: ${res.status}`)
      if (res.whatsapp_click_to_chat) setWaLink(res.whatsapp_click_to_chat)
      qc.invalidateQueries({ queryKey: ['social-posts'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Post submission failed.'),
  })

  const connectMut = useMutation({
    mutationFn: async () => (await api.post('/social-media/connect-verify', connForm)).data,
    onSuccess: (res) => {
      setErrorMsg(null)
      setFeedback(res.message)
      qc.invalidateQueries({ queryKey: ['social-accounts'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Connection verification failed.'),
  })

  const handleMetaOAuth = async () => {
    try {
      const res = await api.get('/social-media/meta/authorize')
      window.location.href = res.data.authorization_url
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Configure Meta App ID & Secret in Settings first.')
    }
  }

  const handleMediaUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    const res = await api.post('/social-media/upload-media', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
    setPostForm((prev) => ({ ...prev, media_paths: [...prev.media_paths, res.data.file_path] }))
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Social Media &amp; WhatsApp Manager</h1>
        <p className="text-sm text-muted-foreground">
          Publish from one unified composer to our single farm Facebook Page, single Instagram Professional account, and WhatsApp
        </p>
      </div>

      {feedback && <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm">{feedback}</div>}
      {errorMsg && <div className="rounded-lg border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">{errorMsg}</div>}
      {waLink && (
        <div className="rounded-lg border bg-emerald-50 dark:bg-emerald-950/30 p-3 text-sm flex items-center justify-between">
          <span>WhatsApp Click-to-Chat link ready:</span>
          <a href={waLink} target="_blank" rel="noreferrer" className="text-primary font-semibold inline-flex items-center gap-1 hover:underline">
            Open WhatsApp <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      )}

      {/* Single Account Status Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {accounts.map((acc) => (
          <Card key={acc.platform}>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="capitalize">{acc.platform}</CardTitle>
                <Badge variant={acc.is_connected ? 'success' : 'secondary'}>
                  {acc.is_connected ? 'Connected' : 'Not Connected'}
                </Badge>
              </div>
              <CardDescription>
                {acc.is_connected ? acc.account_name || acc.account_identifier : 'Single farm account slot'}
              </CardDescription>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {acc.last_error && <div className="text-destructive">{acc.last_error}</div>}
              {!acc.is_connected && <div>Authorize in Connections tab or use WhatsApp Click-to-Chat fallback.</div>}
            </CardContent>
          </Card>
        ))}
      </div>

      <Tabs defaultValue="composer">
        <TabsList>
          <TabsTrigger value="composer">Unified Post Composer</TabsTrigger>
          <TabsTrigger value="history">Publishing History</TabsTrigger>
          {user?.role === 'admin' && <TabsTrigger value="connections">Account Connections</TabsTrigger>}
        </TabsList>

        <TabsContent value="composer">
          <Card>
            <CardHeader>
              <CardTitle>Compose Farm Post</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <Label>Post Title</Label>
                  <Input value={postForm.title} onChange={(e) => setPostForm({ ...postForm, title: e.target.value })} placeholder="Healthy Boer Bucks Ready for Sale" />
                </div>
                <div>
                  <Label>Hashtags</Label>
                  <Input value={postForm.hashtags} onChange={(e) => setPostForm({ ...postForm, hashtags: e.target.value })} />
                </div>
                <div className="md:col-span-2">
                  <Label>Caption</Label>
                  <Textarea rows={3} value={postForm.caption} onChange={(e) => setPostForm({ ...postForm, caption: e.target.value })} />
                </div>
                <div className="md:col-span-2">
                  <Label>Description / Pricing Details</Label>
                  <Textarea rows={2} value={postForm.description} onChange={(e) => setPostForm({ ...postForm, description: e.target.value })} />
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-4">
                <label className="inline-flex items-center gap-2 text-sm cursor-pointer">
                  <input type="checkbox" checked={postForm.post_facebook} onChange={(e) => setPostForm({ ...postForm, post_facebook: e.target.checked })} />
                  Facebook Page
                </label>
                <label className="inline-flex items-center gap-2 text-sm cursor-pointer">
                  <input type="checkbox" checked={postForm.post_instagram} onChange={(e) => setPostForm({ ...postForm, post_instagram: e.target.checked })} />
                  Instagram Professional
                </label>
                <label className="inline-flex items-center gap-2 text-sm cursor-pointer">
                  <input type="checkbox" checked={postForm.share_whatsapp} onChange={(e) => setPostForm({ ...postForm, share_whatsapp: e.target.checked })} />
                  WhatsApp Share
                </label>
              </div>

              {postForm.share_whatsapp && (
                <div className="max-w-xs">
                  <Label>WhatsApp Recipient Phone (optional for Click-to-Chat)</Label>
                  <Input
                    value={postForm.whatsapp_recipient_phone}
                    onChange={(e) => setPostForm({ ...postForm, whatsapp_recipient_phone: e.target.value })}
                    placeholder="+919876543210"
                  />
                </div>
              )}

              <div className="flex flex-wrap items-center gap-4">
                <label className="inline-flex items-center gap-1.5 px-3 py-2 border rounded-md text-xs cursor-pointer hover:bg-muted">
                  <Upload className="h-4 w-4" /> Attach Goat Photo / Video ({postForm.media_paths.length})
                  <input type="file" accept="image/*,video/*" className="hidden" onChange={handleMediaUpload} />
                </label>

                <label className="inline-flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={postForm.publish_now} onChange={(e) => setPostForm({ ...postForm, publish_now: e.target.checked })} />
                  Publish Immediately
                </label>

                {!postForm.publish_now && (
                  <Input
                    type="datetime-local"
                    value={postForm.scheduled_at}
                    onChange={(e) => setPostForm({ ...postForm, scheduled_at: e.target.value })}
                    className="w-56"
                  />
                )}
              </div>

              <Button onClick={() => publishMut.mutate()} disabled={publishMut.isPending}>
                <Send className="h-4 w-4" /> {postForm.publish_now ? 'Publish Post' : 'Schedule Post'}
              </Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="history">
          <Card>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Title</TableHead>
                    <TableHead>Channels</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Details / Errors</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {posts.map((p) => (
                    <TableRow key={p.id}>
                      <TableCell>
                        <div className="font-medium">{p.title}</div>
                        <div className="text-xs text-muted-foreground truncate max-w-xs">{p.caption}</div>
                      </TableCell>
                      <TableCell className="text-xs">
                        {[p.post_facebook && 'Facebook', p.post_instagram && 'Instagram', p.share_whatsapp && 'WhatsApp']
                          .filter(Boolean)
                          .join(', ')}
                      </TableCell>
                      <TableCell>
                        <Badge variant={p.status === 'Published' ? 'success' : p.status === 'Failed' ? 'destructive' : 'secondary'}>
                          {p.status}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-xs text-muted-foreground max-w-sm">
                        {p.error_message || p.facebook_post_id || p.instagram_media_id || 'OK'}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>

        {user?.role === 'admin' && (
          <TabsContent value="connections">
            <Card>
              <CardHeader>
                <CardTitle>Connect Single Farm Facebook, Instagram &amp; WhatsApp Accounts</CardTitle>
                <CardDescription>
                  No passwords stored. Use Meta OAuth or verify a Meta Graph API token directly against graph.facebook.com.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <div>
                  <Button variant="outline" onClick={handleMetaOAuth}>
                    Authorize Facebook Page &amp; Instagram via Meta OAuth
                  </Button>
                </div>

                <div className="border-t pt-4 grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-2xl">
                  <div>
                    <Label>Platform</Label>
                    <select
                      className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                      value={connForm.platform}
                      onChange={(e) => setConnForm({ ...connForm, platform: e.target.value })}
                    >
                      <option value="facebook">Facebook Page (Single)</option>
                      <option value="instagram">Instagram Professional (Single)</option>
                      <option value="whatsapp">WhatsApp Business Cloud API</option>
                    </select>
                  </div>
                  <div>
                    <Label>Access Token</Label>
                    <Input
                      type="password"
                      value={connForm.access_token}
                      onChange={(e) => setConnForm({ ...connForm, access_token: e.target.value })}
                    />
                  </div>
                  {connForm.platform === 'facebook' && (
                    <div>
                      <Label>Facebook Page ID</Label>
                      <Input value={connForm.page_id} onChange={(e) => setConnForm({ ...connForm, page_id: e.target.value })} />
                    </div>
                  )}
                  {connForm.platform === 'instagram' && (
                    <div>
                      <Label>Instagram Business User ID</Label>
                      <Input value={connForm.ig_user_id} onChange={(e) => setConnForm({ ...connForm, ig_user_id: e.target.value })} />
                    </div>
                  )}
                  {connForm.platform === 'whatsapp' && (
                    <div>
                      <Label>WhatsApp Phone Number ID</Label>
                      <Input value={connForm.phone_number_id} onChange={(e) => setConnForm({ ...connForm, phone_number_id: e.target.value })} />
                    </div>
                  )}
                </div>
                <Button onClick={() => connectMut.mutate()} disabled={connectMut.isPending}>
                  Verify &amp; Save Connection
                </Button>
              </CardContent>
            </Card>
          </TabsContent>
        )}
      </Tabs>
    </div>
  )
}
