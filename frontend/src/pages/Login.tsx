/* frontend/src/pages/Login.tsx — SlotWise Split Frosted Glass Login */
import { useRef, useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { MotionConfig, motion } from 'framer-motion';
import {
  AlertCircle,
  CalendarCheck,
  Eye,
  EyeOff,
  Gauge,
  Loader2,
  Lock,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { BRAND } from '../config/brand';
import GoogleSignInButton from '../components/GoogleSignInButton';
import styles from './Login.module.css';

const DEMO_CHIPS = [
  { label: 'Admin', username: 'admin' },
  { label: 'Clinician', username: 'clinician' },
  { label: 'Coordinator', username: 'coordinator' },
  { label: 'Front desk', username: 'frontdesk' },
  { label: 'Analyst', username: 'analyst' },
  { label: 'Viewer', username: 'viewer' },
] as const;

export default function Login() {
  const { login, demoLogin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const passwordRef = useRef<HTMLInputElement>(null);

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);

  const [usernameError, setUsernameError] = useState('');
  const [passwordError, setPasswordError] = useState('');
  const [serverError, setServerError] = useState('');
  const [pendingNotice, setPendingNotice] = useState('');
  const [loading, setLoading] = useState(false);

  const showDemoAccounts = import.meta.env.VITE_SHOW_DEMO_ACCOUNTS === 'true';

  const navigateAfterLogin = () => {
    const from = (location.state as { from?: { pathname?: string; search?: string } } | null)?.from;
    const dest = from?.pathname && from.pathname !== '/login'
      ? `${from.pathname}${from.search ?? ''}`
      : '/';
    navigate(dest, { replace: true });
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setServerError('');

    const trimmedUser = username.trim();
    let hasError = false;
    if (!trimmedUser) {
      setUsernameError('Username is required');
      hasError = true;
    } else {
      setUsernameError('');
    }
    if (!password) {
      setPasswordError('Password is required');
      hasError = true;
    } else {
      setPasswordError('');
    }
    if (hasError) return;

    setLoading(true);
    try {
      await login(trimmedUser, password, rememberMe);
      navigateAfterLogin();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Sign-in failed. Please try again.';
      setServerError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleChipClick = async (demoUsername: string) => {
    if (loading) return;
    setUsername(demoUsername);
    setUsernameError('');
    setPasswordError('');
    setServerError('');
    setLoading(true);
    try {
      await demoLogin(demoUsername, rememberMe);
      navigateAfterLogin();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Sign-in failed. Please enter your password.';
      setServerError(msg);
      passwordRef.current?.focus();
    } finally {
      setLoading(false);
    }
  };

  return (
    <MotionConfig reducedMotion="user">
      <div className={styles.page}>
        <motion.main
          className={styles.card}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.34, ease: [0.22, 1, 0.36, 1] }}
        >
          {/* Left Brand Panel */}
          <section className={styles.brandPanel} aria-label={`${BRAND.name} overview`}>
            <div className={styles.circleOne} aria-hidden="true" />
            <div className={styles.circleTwo} aria-hidden="true" />

            <div className={styles.brandHeader}>
              <span className={styles.logoMark} aria-hidden="true">
                <CalendarCheck size={22} strokeWidth={2.1} />
              </span>
              <span className={styles.brandName}>{BRAND.name}</span>
            </div>

            <div className={styles.heroBlock}>
              <h1 className={styles.headline}>{BRAND.tagline}</h1>
              <p className={styles.description}>{BRAND.description}</p>

              <ul className={styles.features}>
                <li className={styles.featureItem}>
                  <span className={styles.featureIcon} aria-hidden="true">
                    <Gauge size={15} strokeWidth={2} />
                  </span>
                  <div className={styles.featureText}>
                    <strong>Calibrated risk with uncertainty</strong>
                    <span>Isotonic probabilities with ensemble confidence bounds</span>
                  </div>
                </li>
                <li className={styles.featureItem}>
                  <span className={styles.featureIcon} aria-hidden="true">
                    <Sparkles size={15} strokeWidth={2} />
                  </span>
                  <div className={styles.featureText}>
                    <strong>Explainable predictions</strong>
                    <span>Per-appointment SHAP attributions for scheduling teams</span>
                  </div>
                </li>
                <li className={styles.featureItem}>
                  <span className={styles.featureIcon} aria-hidden="true">
                    <ShieldCheck size={15} strokeWidth={2} />
                  </span>
                  <div className={styles.featureText}>
                    <strong>Role-based access &amp; audited actions</strong>
                    <span>Least-privilege healthcare views with full audit trail</span>
                  </div>
                </li>
              </ul>
            </div>

            <p className={styles.footerNote}>{BRAND.safetyNote}</p>
          </section>

          {/* Right Sign-In Form Panel */}
          <section className={styles.formPanel} aria-label="Sign in form">
            <div className={styles.formHeader}>
              <h2 className={styles.heading}>Welcome back</h2>
              <p className={styles.subtext}>Sign in to your {BRAND.name} workspace</p>
            </div>

            <form onSubmit={handleSubmit} className={styles.form} noValidate>
              <div className={styles.fieldGroup}>
                <label className={styles.label} htmlFor="login-username">
                  Username
                </label>
                <div className={styles.inputWrap}>
                  <span className={styles.inputIcon} aria-hidden="true">
                    <User size={16} strokeWidth={1.8} />
                  </span>
                  <input
                    id="login-username"
                    name="username"
                    type="text"
                    autoComplete="username"
                    autoFocus
                    value={username}
                    onChange={(e) => {
                      setUsername(e.target.value);
                      if (usernameError) setUsernameError('');
                    }}
                    placeholder="Enter username"
                    aria-invalid={!!usernameError}
                    aria-describedby={usernameError ? 'username-error' : undefined}
                    className={`${styles.input} ${usernameError ? styles.inputInvalid : ''}`}
                  />
                </div>
                {usernameError && (
                  <span id="username-error" className={styles.fieldError}>
                    {usernameError}
                  </span>
                )}
              </div>

              <div className={styles.fieldGroup}>
                <label className={styles.label} htmlFor="login-password">
                  Password
                </label>
                <div className={styles.inputWrap}>
                  <span className={styles.inputIcon} aria-hidden="true">
                    <Lock size={16} strokeWidth={1.8} />
                  </span>
                  <input
                    ref={passwordRef}
                    id="login-password"
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      if (passwordError) setPasswordError('');
                    }}
                    placeholder="Enter password"
                    aria-invalid={!!passwordError}
                    aria-describedby={passwordError ? 'password-error' : undefined}
                    className={`${styles.input} ${passwordError ? styles.inputInvalid : ''}`}
                  />
                  <button
                    type="button"
                    className={styles.toggleBtn}
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff size={16} strokeWidth={1.8} /> : <Eye size={16} strokeWidth={1.8} />}
                  </button>
                </div>
                {passwordError && (
                  <span id="password-error" className={styles.fieldError}>
                    {passwordError}
                  </span>
                )}
              </div>

              <div className={styles.metaRow}>
                <label className={styles.rememberLabel}>
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className={styles.checkbox}
                  />
                  <span>Keep me signed in</span>
                </label>
                <span className={styles.forgotText}>Forgot password? Ask an admin</span>
              </div>

              <div aria-live="polite">
                {serverError && (
                  <div role="alert" className={styles.messageBox}>
                    <AlertCircle size={16} strokeWidth={2} aria-hidden="true" />
                    <span>{serverError}</span>
                  </div>
                )}
                {pendingNotice && (
                  <div
                    role="status"
                    className={styles.messageBox}
                    style={{
                      background: 'var(--badge-info-bg)',
                      borderColor: 'var(--badge-info-border)',
                      color: 'var(--badge-info-text)',
                    }}
                  >
                    <ShieldCheck size={16} strokeWidth={2} aria-hidden="true" />
                    <span>{pendingNotice}</span>
                  </div>
                )}
              </div>

              <button type="submit" disabled={loading} className={styles.submitBtn}>
                {loading ? (
                  <>
                    <Loader2 size={16} strokeWidth={2.2} className={styles.spinner} aria-hidden="true" />
                    <span>Signing in…</span>
                  </>
                ) : (
                  <span>Sign in</span>
                )}
              </button>
            </form>

            <GoogleSignInButton
              mode="signin"
              rememberMe={rememberMe}
              disabled={loading}
              onSuccess={navigateAfterLogin}
              onPending={(msg) => {
                setServerError('');
                setPendingNotice(msg);
              }}
              onError={(msg) => {
                setPendingNotice('');
                setServerError(msg);
              }}
            />

            <p className={styles.signupRow} style={{ marginTop: 14 }}>
              Don&apos;t have an account?{' '}
              <Link to="/signup" className={styles.signupLink}>
                Sign up
              </Link>
            </p>

            {showDemoAccounts && (
              <div className={styles.demoSection}>
                <div className={styles.divider}>Demo accounts</div>
                <div className={styles.chips}>
                  {DEMO_CHIPS.map((chip) => (
                    <button
                      key={chip.username}
                      type="button"
                      disabled={loading}
                      className={styles.chip}
                      onClick={() => { void handleChipClick(chip.username); }}
                    >
                      {chip.label}
                    </button>
                  ))}
                </div>
                <p className={styles.demoNote}>
                  Click any role to sign in directly to its demo workspace
                </p>
              </div>
            )}
          </section>
        </motion.main>
      </div>
    </MotionConfig>
  );
}
