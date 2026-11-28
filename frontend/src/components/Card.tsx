/* Shared: Section card container */
interface CardProps {
  children: React.ReactNode;
  title?: string;
  subtitle?: string;
  tint?: 'blue' | 'green' | 'lavender' | 'amber' | 'none';
  className?: string;
  style?: React.CSSProperties;
}

const TINTS: Record<NonNullable<CardProps['tint']>, string> = {
  blue:     'var(--card-bg-blue, #EDF5FC)',
  green:    'var(--card-bg-green, #EFFAF2)',
  lavender: 'var(--card-bg-lavender, #F3EEFF)',
  amber:    'var(--card-bg-amber, #FEF8EA)',
  none:     'var(--card-bg-none, #F8FBFF)',
};

export default function Card({ children, title, subtitle, tint = 'none', className, style }: CardProps) {
  return (
    <div
      className={className}
      style={{
        background: TINTS[tint],
        border: '1px solid var(--card-border, rgba(37, 152, 208, 0.14))',
        borderRadius: 14,
        padding: 20,
        color: 'var(--card-body, #2C443B)',
        ...style,
      }}
    >
      {(title || subtitle) && (
        <div style={{ marginBottom: 14 }}>
          {title && (
            <h2 style={{
              fontSize: '0.9rem', fontWeight: 600,
              color: 'var(--card-title, #15231D)', margin: 0, letterSpacing: '-0.01em',
            }}>
              {title}
            </h2>
          )}
          {subtitle && (
            <p style={{ fontSize: '0.75rem', color: 'var(--card-subtitle, #4B6058)', margin: '3px 0 0' }}>
              {subtitle}
            </p>
          )}
        </div>
      )}
      {children}
    </div>
  );
}
