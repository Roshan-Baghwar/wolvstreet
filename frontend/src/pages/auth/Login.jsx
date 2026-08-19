import { useState } from 'react'
import { AlertCircle, ArrowRight, LockKeyhole, Mail } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { loginAdmin } from '../../api/auth'
import './Login.css'

function Login() {
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()

    setError('')
    setIsSubmitting(true)

    try {
      const data = await loginAdmin(email, password)

      localStorage.setItem('wolvs_access_token', data.access_token)

      navigate('/admin', { replace: true })
    } catch (err) {
      setError(err.message || 'Unable to sign in.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-brand">
          <div className="login-brand-mark">W</div>

          <div>
            <div className="login-brand-name">WOLVS</div>
            <div className="login-brand-product">ACADEMY</div>
          </div>
        </div>

        <div className="login-heading">
          <div className="login-eyebrow">ADMINISTRATION</div>
          <h1>Welcome back</h1>
          <p>Sign in to manage WOLVS Academy.</p>
        </div>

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
          WOLVS Academy Administration
        </div>
      </section>
    </main>
  )
}

export default Login