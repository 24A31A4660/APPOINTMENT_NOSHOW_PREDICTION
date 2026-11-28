/* Shared: Page header component */
interface PageHeaderProps {
  title: string;
  subtitle?: string;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
}

export default function PageHeader({ title, subtitle, icon, actions }: PageHeaderProps) {
  return (
    <div style={{
      display: 'flex',
      alignItems: 'flex-start',
      justifyContent: 'space-between',
      flexWrap: 'wrap',
      marginBottom: '20px',
      gap: '12px',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
        {icon && (
          <div style={{
            width: 36, height: 36,
            borderRadius: 10,
            background: 'linear-gradient(135deg, rgba(37,152,208,0.16) 0%, rgba(168,244,245,0.28) 100%)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            color: 'var(--color-primary, #0284C7)', flexShrink: 0,
          }}>
            {icon}
          </div>
        )}
        <div>
          <h1 style={{
            fontSize: '1.125rem', fontWeight: 700,
            color: 'var(--color-text-primary, #15231D)', letterSpacing: '-0.02em',
            margin: 0, lineHeight: 1.2,
          }}>
            {title}
          </h1>
          {subtitle && (
            <p style={{ fontSize: '0.78rem', color: 'var(--color-text-secondary, #475B53)', margin: '3px 0 0', lineHeight: 1.4 }}>
              {subtitle}
            </p>
          )}
        </div>
      </div>
      {actions && <div style={{ display: 'flex', gap: 8, flexShrink: 0 }}>{actions}</div>}
    </div>
  );
}
