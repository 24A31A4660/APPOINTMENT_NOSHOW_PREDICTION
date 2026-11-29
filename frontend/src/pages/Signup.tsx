/* frontend/src/pages/Signup.tsx — SlotWise Self-Registration (Admin Approval Required) */
import { useMemo, useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { MotionConfig, motion } from 'framer-motion';
import {
  AlertCircle,
  ArrowLeft,
  AtSign,
  Briefcase,
  CalendarCheck,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  User,
} from 'lucide-react';
import { BRAND } from '../config/brand';
import GoogleSignInButton from '../components/GoogleSignInButton';
import { requestSignup } from '../services/api';
import loginStyles from './Login.module.css';
import styles from './Signup.module.css';

const REQUESTABLE_ROLES = [
  { value: 'clinician', label: 'Clinician' },
  { value: 'care_coordinator', label: 'Care Coordinator' },
  { value: 'front_desk', label: 'Front Desk' },
  { value: 'analyst', label: 'Analyst' },
  { value: 'viewer', label: 'Viewer' },
] as const;

const CLIENT_COMMON_PASSWORDS = new Set([
  '1234567890',
  '0123456789',
  '1111111111',
  '0000000000',
  '123456789012',
  'password123',
  'password1234',
  'password!123',
  'passw0rd123',
  'qwerty1234',
  'qwerty12345',
  'qwertyuiop',
  'abcdefghij',
  'admin12345',
  'admin123456',
  'welcome123',
  'welcome1234',
  'letmein123',
  'changeme123',
  'iloveyou12',
  'slotwise123',
  'healthcare1',
  'appointment',
]);

const EMAIL_RE = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
const USERNAME_RE = /^[a-zA-Z0-9_.-]{3,50}$/;

function evaluatePasswordStrength(pw: string): {
  score: number;
  label: string;
  color: string;
} {
  if (!pw) return { score: 0, label: 'Minimum 10 characters', color: 'var(--color-divider)' };
  if (pw.length < 10 || CLIENT_COMMON_PASSWORDS.has(pw.trim().toLowerCase())) {
    return { score: 25, label: 'Too weak', color: 'var(--color-danger)' };
  }
  let classes = 0;
  if (/[a-z]/.test(pw)) classes += 1;
  if (/[A-Z]/.test(pw)) classes += 1;
  if (/\d/.test(pw)) classes += 1;
  if (/[^a-zA-Z0-9]/.test(pw)) classes += 1;
  if (pw.length >= 14 && classes >= 3) {
    return { score: 100, label: 'Strong', color: '#19b947' };
  }
  if (classes >= 2) {
    return { score: 70, label: 'Good', color: '#0ea5a8' };
  }
  return { score: 45, label: 'Fair — add numbers or symbols', color: '#d97706' };
}

export default function Signup() {
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [requestedRole, setRequestedRole] = useState<string>('viewer');
  const [website, setWebsite] = useState(''); // Honeypot

  const [showPw, setShowPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [serverError, setServerError] = useState('');
  const [submittedMessage, setSubmittedMessage] = useState('');

  const [errors, setErrors] = useState<Record<string, string>>({});

  const strength = useMemo(() => evaluatePasswordStrength(password), [password]);

  const clearFieldError = (key: string) => {
    if (errors[key]) {
      setErrors((prev) => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
    }
  };

  const validate = (): boolean => {
    const next: Record<string, string> = {};
    const cleanName = fullName.trim();
    const cleanEmail = email.trim().toLowerCase();
    const cleanUser = username.trim();

    if (cleanName.length < 2) {
      next.fullName = 'Please enter your full name (at least 2 characters).';
    }
    if (!EMAIL_RE.test(cleanEmail)) {
      next.email = 'Please enter a valid email address.';
    }
    if (!USERNAME_RE.test(cleanUser)) {
      next.username = 'Use 3–50 letters, numbers, underscores, dots, or hyphens.';
    }
    if (password.length < 10) {
      next.password = 'Password must be at least 10 characters long.';
    } else if (CLIENT_COMMON_PASSWORDS.has(password.trim().toLowerCase())) {
      next.password = 'This password is too common. Choose a stronger password.';
    } else if (cleanUser && password.trim().toLowerCase() === cleanUser.toLowerCase()) {
      next.password = 'Password cannot match your username.';
    }
    if (confirmPassword !== password) {
      next.confirmPassword = 'Passwords do not match.';
    }
    if (!REQUESTABLE_ROLES.some((r) => r.value === requestedRole)) {
      next.requestedRole = 'Please select a requested role.';
    }

    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setServerError('');
    if (!validate()) return;

    setLoading(true);
    try {
      const resp = await requestSignup({
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        username: username.trim(),
        password,
        requested_role: requestedRole,
        website,
      });
      setSubmittedMessage(resp.message);
      setPassword('');
      setConfirmPassword('');
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Unable to submit registration request.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <MotionConfig reducedMotion="user">
      <div className={loginStyles.page}>
        <motion.main
          className={loginStyles.card}
          initial={{ opacity: 0, y: 18, scale: 0.985 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
        >
          {/* Left Brand Panel */}
          <section className={loginStyles.brandPanel} aria-label={`${BRAND.name} overview`}>
            <div className={loginStyles.circleOne} aria-hidden="true" />
            <div className={loginStyles.circleTwo} aria-hidden="true" />

            <div className={loginStyles.brandHeader}>
              <div className={loginStyles.logoMark} aria-hidden="true">
                <CalendarCheck size={22} strokeWidth={2.1} />
              </div>
              <span className={loginStyles.brandName}>{BRAND.name}</span>
            </div>

            <div className={loginStyles.heroBlock}>
              <h1 className={loginStyles.headline}>{BRAND.tagline}</h1>
              <p className={loginStyles.description}>{BRAND.description}</p>

              <ul className={loginStyles.features}>
                <li className={loginStyles.featureItem}>
                  <span className={loginStyles.featureIcon} aria-hidden="true">
                    <ShieldCheck size={15} strokeWidth={2} />
                  </span>
                  <div className={loginStyles.featureText}>
                    <strong>Admin-verified onboarding</strong>
                    <span>Every new account waits in pending status until an admin assigns a role</span>
                  </div>
                </li>
                <li className={loginStyles.featureItem}>
                  <span className={loginStyles.featureIcon} aria-hidden="true">
                    <Briefcase size={15} strokeWidth={2} />
                  </span>
                  <div className={loginStyles.featureText}>
                    <strong>Least-privilege access</strong>
                    <span>Only your assigned clinical or operational permissions are unlocked</span>
                  </div>
                </li>
              </ul>
            </div>

            <p className={loginStyles.footerNote}>{BRAND.safetyNote}</p>
          </section>

          {/* Right Sign-Up Panel */}
          <section className={loginStyles.formPanel} aria-label="Sign up form">
            <div className={loginStyles.formHeader}>
              <h2 className={loginStyles.heading}>Request an account</h2>
              <p className={loginStyles.subtext}>Register for access to your {BRAND.name} workspace</p>
            </div>

            {submittedMessage ? (
              <div role="status" aria-live="polite" className={styles.successCard}>
                <div className={styles.successHeader}>
                  <CheckCircle2 size={20} strokeWidth={2.2} aria-hidden="true" />
                  <span>Request submitted</span>
                </div>
                <p className={styles.successBody}>{submittedMessage}</p>
                <p className={styles.successHint}>
                  An admin must approve your account before you can sign in. Your assigned role is set during review.
                </p>
                <Link to="/login" className={styles.backBtn}>
                  <ArrowLeft size={16} strokeWidth={2} aria-hidden="true" />
                  <span>Back to sign in</span>
                </Link>
              </div>
            ) : (
              <>
              <form onSubmit={handleSubmit} className={`${loginStyles.form} ${styles.signupForm}`} noValidate>
                <div className={styles.noticeBanner}>
                  <ShieldCheck size={16} strokeWidth={2} style={{ flexShrink: 0, marginTop: 1 }} aria-hidden="true" />
                  <span>An admin must approve your account before you can sign in.</span>
                </div>

                {/* Honeypot anti-bot field */}
                <input
                  type="text"
                  name="website"
                  value={website}
                  onChange={(e) => setWebsite(e.target.value)}
                  tabIndex={-1}
                  autoComplete="off"
                  aria-hidden="true"
                  className={styles.honeypot}
                />

                <div className={styles.rowTwo}>
                  <div className={loginStyles.fieldGroup}>
                    <label className={loginStyles.label} htmlFor="signup-full-name">
                      Full name
                    </label>
                    <div className={loginStyles.inputWrap}>
                      <span className={loginStyles.inputIcon} aria-hidden="true">
                        <User size={16} strokeWidth={1.8} />
                      </span>
                      <input
                        id="signup-full-name"
                        name="full_name"
                        type="text"
                        autoComplete="name"
                        value={fullName}
                        onChange={(e) => {
                          setFullName(e.target.value);
                          clearFieldError('fullName');
                        }}
                        placeholder="Dr. Maya Rao"
                        aria-invalid={!!errors.fullName}
                        className={`${loginStyles.input} ${errors.fullName ? loginStyles.inputInvalid : ''}`}
                      />
                    </div>
                    {errors.fullName && <span className={loginStyles.fieldError}>{errors.fullName}</span>}
                  </div>

                  <div className={loginStyles.fieldGroup}>
                    <label className={loginStyles.label} htmlFor="signup-username">
                      Username
                    </label>
                    <div className={loginStyles.inputWrap}>
                      <span className={loginStyles.inputIcon} aria-hidden="true">
                        <AtSign size={16} strokeWidth={1.8} />
                      </span>
                      <input
                        id="signup-username"
                        name="username"
                        type="text"
                        autoComplete="username"
                        value={username}
                        onChange={(e) => {
                          setUsername(e.target.value);
                          clearFieldError('username');
                        }}
                        placeholder="maya_rao"
                        aria-invalid={!!errors.username}
                        className={`${loginStyles.input} ${errors.username ? loginStyles.inputInvalid : ''}`}
                      />
                    </div>
                    {errors.username && <span className={loginStyles.fieldError}>{errors.username}</span>}
                  </div>
                </div>

                <div className={styles.rowTwo}>
                  <div className={loginStyles.fieldGroup}>
                    <label className={loginStyles.label} htmlFor="signup-email">
                      Work email
                    </label>
                    <div className={loginStyles.inputWrap}>
                      <span className={loginStyles.inputIcon} aria-hidden="true">
                        <Mail size={16} strokeWidth={1.8} />
                      </span>
                      <input
                        id="signup-email"
                        name="email"
                        type="email"
                        autoComplete="email"
                        value={email}
                        onChange={(e) => {
                          setEmail(e.target.value);
                          clearFieldError('email');
                        }}
                        placeholder="maya@clinic.org"
                        aria-invalid={!!errors.email}
                        className={`${loginStyles.input} ${errors.email ? loginStyles.inputInvalid : ''}`}
                      />
                    </div>
                    {errors.email && <span className={loginStyles.fieldError}>{errors.email}</span>}
                  </div>

                  <div className={loginStyles.fieldGroup}>
                    <label className={loginStyles.label} htmlFor="signup-role">
                      Requested role
                    </label>
                    <div className={loginStyles.inputWrap}>
                      <span className={loginStyles.inputIcon} aria-hidden="true">
                        <Briefcase size={16} strokeWidth={1.8} />
                      </span>
                      <select
                        id="signup-role"
                        name="requested_role"
                        value={requestedRole}
                        onChange={(e) => {
                          setRequestedRole(e.target.value);
                          clearFieldError('requestedRole');
                        }}
                        aria-invalid={!!errors.requestedRole}
                        className={styles.selectInput}
                      >
                        {REQUESTABLE_ROLES.map((r) => (
                          <option key={r.value} value={r.value}>
                            {r.label}
                          </option>
                        ))}
                      </select>
                    </div>
                    {errors.requestedRole && <span className={loginStyles.fieldError}>{errors.requestedRole}</span>}
                  </div>
                </div>

                <div className={loginStyles.fieldGroup}>
                  <label className={loginStyles.label} htmlFor="signup-password">
                    Password (10+ characters)
                  </label>
                  <div className={loginStyles.inputWrap}>
                    <span className={loginStyles.inputIcon} aria-hidden="true">
                      <Lock size={16} strokeWidth={1.8} />
                    </span>
                    <input
                      id="signup-password"
                      name="password"
                      type={showPw ? 'text' : 'password'}
                      autoComplete="new-password"
                      value={password}
                      onChange={(e) => {
                        setPassword(e.target.value);
                        clearFieldError('password');
                      }}
                      placeholder="At least 10 characters"
                      aria-invalid={!!errors.password}
                      className={`${loginStyles.input} ${errors.password ? loginStyles.inputInvalid : ''}`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPw((v) => !v)}
                      aria-label={showPw ? 'Hide password' : 'Show password'}
                      className={loginStyles.toggleBtn}
                    >
                      {showPw ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                  <div className={styles.strengthRow}>
                    <div className={styles.strengthTrack} aria-hidden="true">
                      <div
                        className={styles.strengthFill}
                        style={{ width: `${strength.score}%`, backgroundColor: strength.color }}
                      />
                    </div>
                    <span className={styles.strengthLabel}>{strength.label}</span>
                  </div>
                  {errors.password && <span className={loginStyles.fieldError}>{errors.password}</span>}
                </div>

                <div className={loginStyles.fieldGroup}>
                  <label className={loginStyles.label} htmlFor="signup-confirm-password">
                    Confirm password
                  </label>
                  <div className={loginStyles.inputWrap}>
                    <span className={loginStyles.inputIcon} aria-hidden="true">
                      <Lock size={16} strokeWidth={1.8} />
                    </span>
                    <input
                      id="signup-confirm-password"
                      name="confirm_password"
                      type={showConfirmPw ? 'text' : 'password'}
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => {
                        setConfirmPassword(e.target.value);
                        clearFieldError('confirmPassword');
                      }}
                      placeholder="Re-enter password"
                      aria-invalid={!!errors.confirmPassword}
                      className={`${loginStyles.input} ${errors.confirmPassword ? loginStyles.inputInvalid : ''}`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPw((v) => !v)}
                      aria-label={showConfirmPw ? 'Hide confirm password' : 'Show confirm password'}
                      className={loginStyles.toggleBtn}
                    >
                      {showConfirmPw ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                  {errors.confirmPassword && (
                    <span className={loginStyles.fieldError}>{errors.confirmPassword}</span>
                  )}
                </div>

                <div aria-live="polite">
                  {serverError && (
                    <div role="alert" className={loginStyles.messageBox}>
                      <AlertCircle size={16} strokeWidth={2} aria-hidden="true" />
                      <span>{serverError}</span>
                    </div>
                  )}
                </div>

                <button type="submit" disabled={loading} className={loginStyles.submitBtn}>
                  {loading ? (
                    <>
                      <Loader2 size={16} strokeWidth={2.2} className={loginStyles.spinner} aria-hidden="true" />
                      <span>Submitting request…</span>
                    </>
                  ) : (
                    <span>Request access</span>
                  )}
                </button>
              </form>

              <GoogleSignInButton
                mode="signup"
                disabled={loading}
                onSuccess={() => navigate('/', { replace: true })}
                onPending={(msg) => {
                  setServerError('');
                  setSubmittedMessage(msg);
                }}
                onError={(msg) => setServerError(msg)}
              />

              <p className={loginStyles.signupRow} style={{ marginTop: 14 }}>
                Already have an account?{' '}
                <Link to="/login" className={loginStyles.signupLink}>
                  Back to sign in
                </Link>
              </p>
              </>
            )}
          </section>
        </motion.main>
      </div>
    </MotionConfig>
  );
}
