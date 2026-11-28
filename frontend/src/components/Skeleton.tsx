/* Shared: Loading skeleton */
import styles from './Skeleton.module.css';

interface SkeletonProps {
  height?: number | string;
  width?: number | string;
  radius?: number;
}

export default function Skeleton({ height = 20, width = '100%', radius = 6 }: SkeletonProps) {
  return (
    <div
      className={styles.skeleton}
      style={{ height, width, borderRadius: radius }}
      aria-label="Loading…"
      role="status"
    />
  );
}

export function SkeletonBlock({ lines = 3 }: { lines?: number }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {Array.from({ length: lines }).map((_, i) => (
        <Skeleton key={i} height={16} width={i === lines - 1 ? '60%' : '100%'} />
      ))}
    </div>
  );
}
