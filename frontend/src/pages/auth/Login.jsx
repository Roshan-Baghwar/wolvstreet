import { useState } from 'react'
import { AlertCircle, ArrowRight, LockKeyhole, Mail } from 'lucide-react'
import { Navigate, useNavigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext'
import './Login.css'
import { returnDestination } from '../../auth/returnDestination'

function Login() {
  const navigate = useNavigate()
  const destination = returnDestination(useLocation().state?.from)
  const { isAuthenticated, isLoading, login, sessionExpired } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()

    setError('')
    setIsSubmitting(true)

    try {
      await login(email, password)
      navigate(destination, { replace: true })
    } catch (err) {
      setError(err.message || 'Unable to sign in.')
    } finally {
      setIsSubmitting(false)
    }
  }

  if (isLoading) {
    return (
      <main className="login-page" role="status" aria-live="polite">
        <span>Validating session...</span>
      </main>
    )
  }

  if (isAuthenticated) {
    return <Navigate to={destination} replace />
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-brand">
          <div className="login-brand-mark">W</div>

          <div>
            <div className="login-brand-name admin-wordmark">WOLVSTREET.</div>
            <div className="login-brand-product">ADMIN CONSOLE</div>
          </div>
        </div>

        <div className="login-heading">
          <div className="login-eyebrow">ADMINISTRATION</div>
          <h1>Welcome back</h1>
          <p>Sign in to the WOLVSTREET admin console.</p>
        </div>

        {sessionExpired && <p role="status">Your session expired. Please sign in again.</p>}
        {error && (
          <div className="login-error" role="alert">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        <form className="login-form" onSubmit={handleSubmit}>
          <label className="login-field">
            <span>Email</span>

            <div className="login-input-wrapper">
              <Mail size={17} aria-hidden="true" />

              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="admin@example.com"
                autoComplete="email"
                required
              />
            </div>
          </label>

          <label className="login-field">
            <span>Password</span>

            <div className="login-input-wrapper">
              <LockKeyhole size={17} aria-hidden="true" />

              <input
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Enter your password"
                autoComplete="current-password"
                required
              />
            </div>
          </label>

          <button
            type="submit"
            className="login-submit"
            disabled={isSubmitting}
          >
            <span>
              {isSubmitting ? 'Signing in...' : 'Sign in'}
            </span>

            {!isSubmitting && (
              <ArrowRight size={17} aria-hidden="true" />
            )}
          </button>
        </form>

        <div className="login-footer">
          WOLVSTREET Administration
        </div>
      </section>
    </main>
  )
}

export default Login
