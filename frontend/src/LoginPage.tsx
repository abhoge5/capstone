import { useState, type FormEvent } from 'react'
import { Activity, ArrowRight, Eye, EyeOff, ShieldCheck } from 'lucide-react'
import { useAuth } from './AuthContext'

export function LoginPage() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!username.trim() || !password) { setError('Enter your username and password.'); return }
    setError('')
    setLoading(true)
    try {
      await login(username.trim(), password)
      setPassword('')
    } catch {
      setPassword('')
      setError('Unable to sign in. Check your credentials and connection.')
    } finally { setLoading(false) }
  }

  return <main className="login-page">
    <div className="login-header"><div className="login-brand"><span><Activity size={21} /></span> NetPulse</div><span className="login-header-label">NETWORK OPERATIONS</span></div>
    <div className="login-content"><div className="login-intro"><span className="login-icon"><ShieldCheck size={23} /></span><p className="login-eyebrow">SECURE ACCESS</p><h1>Welcome back.</h1><p>Sign in to your network workspace.</p></div>
      <form className="login-form" onSubmit={submit}>
        <label htmlFor="login-username">Username</label><input id="login-username" autoComplete="username" value={username} onChange={(event) => setUsername(event.target.value)} required />
        <label htmlFor="login-password">Password</label><div className="password-input"><input id="login-password" type={showPassword ? 'text' : 'password'} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /><button type="button" title={showPassword ? 'Hide password' : 'Show password'} aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword((value) => !value)}>{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button></div>
        {error && <p className="login-error" role="alert">{error}</p>}
        <button className="login-submit" disabled={loading} type="submit">{loading ? 'Signing in...' : 'Sign in'} <ArrowRight size={17} /></button>
      </form>
    </div><div className="login-footer">NETPULSE / NETWORK OPERATIONS</div>
  </main>
}