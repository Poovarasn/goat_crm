import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ExternalLink, Loader2, QrCode, Send, Smartphone, Unplug, Upload } from 'lucide-react'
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
  const [easyPhone, setEasyPhone] = useState('')
  const [easyName, setEasyName] = useState('Farm WhatsApp')
  const [easyFbHandle, setEasyFbHandle] = useState('')
  const [easyIgHandle, setEasyIgHandle] = useState('')
  const [autoMetaToken, setAutoMetaToken] = useState('')
  const [testWaPhone, setTestWaPhone] = useState('')
  const [testWaMsg, setTestWaMsg] = useState('Hello from Goat Farm CRM!')

  const { data: accounts = [] } = useQuery<any[]>({
    queryKey: ['social-accounts'],
    queryFn: async () => (await api.get('/social-media/accounts')).data,
  })
  const { data: qrState, refetch: refetchQr } = useQuery<any>({
    queryKey: ['whatsapp-qr-status'],
    queryFn: async () => (await api.get('/social-media/whatsapp-qr/status')).data,
    refetchInterval: (query) => {
      const st = query.state.data?.status
      return st === 'qr' || st === 'connecting' ? 2000 : false
    },
  })

  useEffect(() => {
    if (qrState?.status === 'connected') {
      qc.invalidateQueries({ queryKey: ['social-accounts'] })
    }
  }, [qrState?.status, qc])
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

  const qrConnectMut = useMutation({
    mutationFn: async () => (await api.post('/social-media/whatsapp-qr/connect')).data,
    onSuccess: () => {
      setErrorMsg(null)
      refetchQr()
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Could not start WhatsApp QR scanner.'),
  })

  const qrDisconnectMut = useMutation({
    mutationFn: async () => (await api.post('/social-media/whatsapp-qr/disconnect')).data,
    onSuccess: () => {
      setFeedback('WhatsApp QR session disconnected.')
      refetchQr()
      qc.invalidateQueries({ queryKey: ['social-accounts'] })
    },
  })

  const easyWaMut = useMutation({
    mutationFn: async () =>
      (await api.post('/social-media/whatsapp/easy-connect', { phone_number: easyPhone, account_name: easyName })).data,
    onSuccess: (res) => {
      setErrorMsg(null)
      setFeedback(res.message)
      qc.invalidateQueries({ queryKey: ['social-accounts'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Could not connect WhatsApp number.'),
  })

  const testQrSendMut = useMutation({
    mutationFn: async () =>
      (await api.post('/social-media/whatsapp-qr/send', { recipient_phone: testWaPhone, message: testWaMsg })).data,
    onSuccess: (res) => {
      if (res.sent_via_qr) {
        setErrorMsg(null)
        setFeedback(`WhatsApp message sent via QR session!`)
      } else {
        setErrorMsg(res.error || 'Could not send test message.')
      }
    },
  })

  const easySocialMut = useMutation({
    mutationFn: async (vars: { platform: 'facebook' | 'instagram'; handle_or_url: string }) =>
      (await api.post('/social-media/meta/easy-link', vars)).data,
    onSuccess: (res) => {
      setErrorMsg(null)
      setFeedback(res.message)
      qc.invalidateQueries({ queryKey: ['social-accounts'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Could not connect account.'),
  })

  const autoMetaMut = useMutation({
    mutationFn: async () =>
      (await api.post('/social-media/meta/auto-discover', { access_token: autoMetaToken })).data,
    onSuccess: (res) => {
      setErrorMsg(null)
      setFeedback(res.message)
      setAutoMetaToken('')
      qc.invalidateQueries({ queryKey: ['social-accounts'] })
    },
    onError: (err: any) => setErrorMsg(err.response?.data?.detail || 'Auto-discover failed.'),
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
          <TabsContent value="connections" className="space-y-4">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {/* 1. WhatsApp QR Scanner Connect (OpenWA-style) */}
              <Card className="border-emerald-500/30">
                <CardHeader>
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="flex items-center gap-2 text-base">
                      <QrCode className="h-4 w-4 text-emerald-600" />
                      WhatsApp QR Scanner Connect
                    </CardTitle>
                    <Badge
                      variant={
                        qrState?.status === 'connected'
                          ? 'success'
                          : qrState?.status === 'qr' || qrState?.status === 'connecting'
                            ? 'warning'
                            : 'secondary'
                      }
                    >
                      {qrState?.status === 'connected'
                        ? `Connected (${qrState.phone || 'Linked'})`
                        : qrState?.status === 'qr'
                          ? 'Scan QR Code'
                          : qrState?.status === 'connecting'
                            ? 'Generating QR...'
                            : 'Not Connected'}
                    </Badge>
                  </div>
                  <CardDescription>
                    Scan with your phone&apos;s WhatsApp (Linked Devices → Link a Device) — no Meta API tokens required.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {qrState?.status === 'qr' && qrState?.qr_data_url && (
                    <div className="flex flex-col items-center gap-2 rounded-xl border bg-white p-4">
                      <img src={qrState.qr_data_url} alt="WhatsApp QR Code" className="h-56 w-56 rounded" />
                      <p className="text-xs text-slate-600 text-center">
                        Open WhatsApp → Menu / Settings → <strong>Linked Devices</strong> → <strong>Link a Device</strong>
                      </p>
                    </div>
                  )}

                  {qrState?.status === 'connected' && (
                    <div className="space-y-3 rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-3">
                      <div className="flex items-center gap-2 text-xs font-medium text-emerald-700 dark:text-emerald-400">
                        <CheckCircle2 className="h-4 w-4" />
                        Linked to {qrState.name || 'WhatsApp'} (+{qrState.phone})
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <Input
                          value={testWaPhone}
                          onChange={(e) => setTestWaPhone(e.target.value)}
                          placeholder="Test phone (e.g. 919876543210)"
                          className="h-8 text-xs"
                        />
                        <Input
                          value={testWaMsg}
                          onChange={(e) => setTestWaMsg(e.target.value)}
                          placeholder="Test message"
                          className="h-8 text-xs"
                        />
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => testQrSendMut.mutate()}
                        disabled={testQrSendMut.isPending || !testWaPhone}
                      >
                        <Send className="h-3.5 w-3.5" />
                        {testQrSendMut.isPending ? 'Sending...' : 'Send Test WhatsApp'}
                      </Button>
                    </div>
                  )}

                  {qrState?.error && <div className="text-xs text-destructive">{qrState.error}</div>}

                  <div className="flex flex-wrap gap-2">
                    {qrState?.status !== 'connected' ? (
                      <Button onClick={() => qrConnectMut.mutate()} disabled={qrConnectMut.isPending}>
                        {qrConnectMut.isPending || qrState?.status === 'connecting' ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <QrCode className="h-4 w-4" />
                        )}
                        {qrState?.status === 'qr' ? 'Refresh QR Code' : 'Generate QR Code & Connect'}
                      </Button>
                    ) : (
                      <Button variant="destructive" size="sm" onClick={() => qrDisconnectMut.mutate()} disabled={qrDisconnectMut.isPending}>
                        <Unplug className="h-4 w-4" /> Disconnect QR Session
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>

              {/* 2. Easy WhatsApp Number Connect (Zero Setup) */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Smartphone className="h-4 w-4 text-primary" />
                    Easy WhatsApp Connect (Click-to-Chat)
                  </CardTitle>
                  <CardDescription>
                    Fastest option: just enter your farm WhatsApp number—no QR scan or Meta Business approval needed.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div>
                    <Label>Farm WhatsApp Number (with Country Code)</Label>
                    <Input
                      value={easyPhone}
                      onChange={(e) => setEasyPhone(e.target.value)}
                      placeholder="e.g. 919876543210"
                    />
                  </div>
                  <div>
                    <Label>Display Label</Label>
                    <Input
                      value={easyName}
                      onChange={(e) => setEasyName(e.target.value)}
                      placeholder="Farm WhatsApp"
                    />
                  </div>
                  <Button onClick={() => easyWaMut.mutate()} disabled={easyWaMut.isPending || !easyPhone.trim()}>
                    {easyWaMut.isPending ? 'Connecting...' : 'Enable Easy WhatsApp'}
                  </Button>
                </CardContent>
              </Card>
            </div>

            {/* 3. Easy Facebook & Instagram Connect (Zero API Setup) */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Easy Facebook &amp; Instagram Connect</CardTitle>
                  <CardDescription>
                    Fastest way: just enter your Facebook Page link or Instagram @username — no developer app or IDs needed.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex gap-2 items-end">
                    <div className="flex-1">
                      <Label>Facebook Page URL or Name</Label>
                      <Input
                        value={easyFbHandle}
                        onChange={(e) => setEasyFbHandle(e.target.value)}
                        placeholder="e.g. https://facebook.com/MyGoatFarm"
                      />
                    </div>
                    <Button
                      onClick={() => easySocialMut.mutate({ platform: 'facebook', handle_or_url: easyFbHandle })}
                      disabled={easySocialMut.isPending || !easyFbHandle.trim()}
                    >
                      Connect Facebook
                    </Button>
                  </div>
                  <div className="flex gap-2 items-end">
                    <div className="flex-1">
                      <Label>Instagram @Username or URL</Label>
                      <Input
                        value={easyIgHandle}
                        onChange={(e) => setEasyIgHandle(e.target.value)}
                        placeholder="e.g. @mygoatfarm"
                      />
                    </div>
                    <Button
                      onClick={() => easySocialMut.mutate({ platform: 'instagram', handle_or_url: easyIgHandle })}
                      disabled={easySocialMut.isPending || !easyIgHandle.trim()}
                    >
                      Connect Instagram
                    </Button>
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">1-Click Auto-Connect via Meta Token</CardTitle>
                  <CardDescription>
                    Paste one Meta Access Token to automatically detect &amp; connect both your Facebook Page and Instagram Business account.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div>
                    <Label>Meta User / Page Access Token</Label>
                    <Input
                      type="password"
                      value={autoMetaToken}
                      onChange={(e) => setAutoMetaToken(e.target.value)}
                      placeholder="Paste token from Meta Graph Explorer..."
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button onClick={() => autoMetaMut.mutate()} disabled={autoMetaMut.isPending || !autoMetaToken.trim()}>
                      {autoMetaMut.isPending ? 'Connecting...' : 'Auto-Discover & Connect Both'}
                    </Button>
                    <a
                      href="https://developers.facebook.com/tools/explorer/"
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-md border px-3 py-2 text-xs font-medium hover:bg-muted"
                    >
                      <ExternalLink className="h-3.5 w-3.5" /> Get Token
                    </a>
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* 4. Advanced: Meta OAuth & Manual Token Connect */}
            <Card>
              <CardHeader>
                <CardTitle>Connect Facebook, Instagram &amp; WhatsApp Cloud API</CardTitle>
                <CardDescription>
                  No passwords stored. Use Meta OAuth or paste a Meta Graph API token.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" onClick={handleMetaOAuth}>
                    Authorize Facebook Page &amp; Instagram via Meta OAuth
                  </Button>
                  <a
                    href="https://developers.facebook.com/tools/explorer/"
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-md border px-3 py-2 text-xs font-medium hover:bg-muted"
                  >
                    <ExternalLink className="h-3.5 w-3.5" /> Open Meta Graph Explorer
                  </a>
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
