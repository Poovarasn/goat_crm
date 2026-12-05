import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import api from '@/services/api/client'
import { useAuth } from '@/contexts/AuthContext'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input, Label } from '@/components/ui/input'

const loginSchema = z.object({
  username: z.string().min(2, 'Enter username or email'),
  password: z.string().min(4, 'Password must be at least 4 characters'),
})

type LoginForm = z.infer<typeof loginSchema>

export function LoginPage() {
  const { loginWithToken } = useAuth()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [googleConfigured, setGoogleConfigured] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { username: '', password: '' },
  })

  useEffect(() => {
    const oauthToken = searchParams.get('oauth_token')
    const oauthErr = searchParams.get('error')
    if (oauthToken) {
      loginWithToken(oauthToken).then(() => navigate('/'))
    } else if (oauthErr) {
      setErrorMsg(`Google OAuth error: ${oauthErr}`)
    }
    api
      .get('/auth/google/status')
      .then((res) => setGoogleConfigured(Boolean(res.data?.configured)))
      .catch(() => {})
  }, [searchParams, loginWithToken, navigate])

  const onSubmit = async (values: LoginForm) => {
    setErrorMsg(null)
    try {
      const res = await api.post('/auth/login', values)
      await loginWithToken(res.data.access_token, res.data.user)
      navigate('/')
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Login failed. Please check credentials.')
    }
  }

  const handleGoogleLogin = async () => {
    try {
      const res = await api.get('/auth/google/authorize?purpose=login')
      window.location.href = res.data.authorization_url
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || 'Google OAuth not configured.')
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-emerald-50 via-background to-lime-50 dark:from-emerald-950/30 dark:via-background dark:to-slate-950 p-4">
      <Card className="w-full max-w-md shadow-xl">
        <CardHeader className="text-center space-y-2">
          <div className="mx-auto h-12 w-12 rounded-xl bg-primary text-primary-foreground flex items-center justify-center font-bold text-xl">
            GF
          </div>
          <CardTitle className="text-2xl">Goat Farm CRM &amp; ERP</CardTitle>
          <CardDescription>Local-first livestock, health, inventory &amp; financial management</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {errorMsg && (
            <div className="rounded-md bg-destructive/15 text-destructive px-3 py-2 text-sm">{errorMsg}</div>
          )}
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="username">Username or Email</Label>
              <Input id="username" placeholder="admin or staff" {...register('username')} />
              {errors.username && <p className="text-xs text-destructive">{errors.username.message}</p>}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" placeholder="••••••••" {...register('password')} />
              {errors.password && <p className="text-xs text-destructive">{errors.password.message}</p>}
            </div>
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? 'Signing in...' : 'Sign In'}
            </Button>
          </form>

          {googleConfigured && (
            <Button type="button" variant="outline" className="w-full" onClick={handleGoogleLogin}>
              Sign in with Google
            </Button>
          )}

          <div className="rounded-lg border bg-muted/40 p-3 text-xs space-y-1 text-muted-foreground">
            <div className="font-semibold text-foreground">Default Local Accounts:</div>
            <div>
              Admin: <code className="font-mono text-foreground">admin</code> /{' '}
              <code className="font-mono text-foreground">Admin@123</code>
            </div>
            <div>
              Staff User: <code className="font-mono text-foreground">staff</code> /{' '}
              <code className="font-mono text-foreground">Staff@123</code>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
