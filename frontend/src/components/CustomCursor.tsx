import { useEffect, useRef } from 'react';
import styles from './CustomCursor.module.css';

type CursorMode = 'default' | 'pointer' | 'text' | 'disabled';

const INTERACTIVE_SELECTOR =
  'button, a, [role="button"], select, summary, [tabindex]:not([tabindex="-1"]), label[for], .clickable, input[type="checkbox"], input[type="radio"], input[type="range"], input[type="file"]';
const TEXT_SELECTOR =
  'input:not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="file"]):not([type="submit"]):not([type="button"]), textarea, [contenteditable="true"]';

const TRAIL_COUNT = 6;

function detectMode(target: EventTarget | null): CursorMode {
  if (!(target instanceof Element)) return 'default';
  if (target.closest(':disabled, [aria-disabled="true"]')) return 'disabled';
  if (target.closest(TEXT_SELECTOR)) return 'text';
  if (target.closest(INTERACTIVE_SELECTOR)) return 'pointer';
  return 'default';
}

function clamp(v: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, v));
}

export default function CustomCursor() {
  const leadRef = useRef<HTMLDivElement>(null);
  const tiltRef = useRef<HTMLDivElement>(null);
  const trailRefs = useRef<Array<HTMLSpanElement | null>>([]);
  const rippleHostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;

    const coarse = window.matchMedia('(hover: none) and (pointer: coarse)').matches;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (coarse || reduced) return;

    document.body.classList.add('custom-cursor-active');

    let mouseX = -200;
    let mouseY = -200;
    let prevX = -200;
    let prevY = -200;
    let tilt = 0;
    let targetTilt = 0;
    let speedEnergy = 0;
    let visible = false;
    let pressed = false;
    let mode: CursorMode = 'default';
    let lastTime = performance.now();
    let lastMoveTime = lastTime;
    let lastTarget: Element | null = null;
    let rafId = 0;

    const trailPos = Array.from({ length: TRAIL_COUNT }, () => ({ x: -200, y: -200 }));

    const applyState = () => {
      const lead = leadRef.current;
      if (!lead) return;
      lead.dataset.visible = visible ? 'true' : 'false';
      lead.dataset.mode = mode;
      lead.dataset.pressed = pressed ? 'true' : 'false';
    };

    const hideCursor = () => {
      visible = false;
      pressed = false;
      speedEnergy = 0;
      targetTilt = 0;
      mode = 'default';
      lastTarget = null;
      applyState();
    };

    const spawnRipple = (x: number, y: number) => {
      const host = rippleHostRef.current;
      if (!host) return;
      const el = document.createElement('span');
      el.className = styles.ripple;
      el.style.transform = `translate3d(${x}px, ${y}px, 0)`;
      host.appendChild(el);
      window.setTimeout(() => el.remove(), 340);
    };

    const onMouseMove = (e: MouseEvent) => {
      mouseX = e.clientX;
      mouseY = e.clientY;
      lastMoveTime = performance.now();

      if (!visible) {
        prevX = mouseX;
        prevY = mouseY;
        for (const p of trailPos) {
          p.x = mouseX;
          p.y = mouseY;
        }
        visible = true;
      }

      const dx = mouseX - prevX;
      const dy = mouseY - prevY;
      prevX = mouseX;
      prevY = mouseY;

      const dist = Math.hypot(dx, dy);
      speedEnergy = clamp(speedEnergy + dist * 0.04, 0, 1);
      targetTilt = mode === 'default' ? clamp(dx * 0.35, -10, 10) : 0;

      lastTarget = e.target instanceof Element ? e.target : null;
      mode = detectMode(e.target);

      if (leadRef.current) {
        leadRef.current.style.transform = `translate3d(${mouseX}px, ${mouseY}px, 0)`;
      }
      applyState();
    };

    const onMouseDown = (e: MouseEvent) => {
      pressed = true;
      mouseX = e.clientX;
      mouseY = e.clientY;
      lastMoveTime = performance.now();
      lastTarget = e.target instanceof Element ? e.target : null;
      mode = detectMode(e.target);
      applyState();
      if (mode !== 'disabled') {
        spawnRipple(mouseX, mouseY);
      }
    };

    const onMouseUp = () => {
      pressed = false;
      // Clear stale pointer cursor immediately if clicked target unmounted during navigation
      if (lastTarget && !lastTarget.isConnected) {
        hideCursor();
        return;
      }
      applyState();
    };

    const onMouseLeave = () => {
      hideCursor();
    };

    const tick = (now: number) => {
      const dt = Math.min((now - lastTime) / 1000, 0.05);
      lastTime = now;

      // Clear stale cursor when clicked DOM element disappears (route navigation) or after inactivity
      if (visible) {
        if ((lastTarget && !lastTarget.isConnected) || now - lastMoveTime > 1500) {
          hideCursor();
        }
      }

      // Smooth velocity tilt decay
      const tiltFollow = 1 - Math.exp(-20 * dt);
      tilt += (targetTilt - tilt) * tiltFollow;
      targetTilt *= Math.exp(-16 * dt);

      // Trail energy fades smoothly to 0 when mouse stops
      speedEnergy *= Math.exp(-14 * dt);
      if (speedEnergy < 0.02) speedEnergy = 0;

      if (tiltRef.current) {
        tiltRef.current.style.transform = `rotate(${tilt.toFixed(2)}deg)`;
      }

      // Smooth chain follow for micro motion trail (visible only while moving)
      const chainEase = 1 - Math.exp(-34 * dt);
      let leaderX = mouseX;
      let leaderY = mouseY;

      for (let i = 0; i < TRAIL_COUNT; i++) {
        const node = trailPos[i];
        node.x += (leaderX - node.x) * chainEase;
        node.y += (leaderY - node.y) * chainEase;
        leaderX = node.x;
        leaderY = node.y;

        const el = trailRefs.current[i];
        if (el) {
          const factor = 1 - i / TRAIL_COUNT;
          const opacity = visible ? speedEnergy * factor * 0.42 : 0;
          const scale = 0.4 + factor * 0.6;
          el.style.transform = `translate3d(${node.x}px, ${node.y}px, 0) scale(${scale.toFixed(2)})`;
          el.style.opacity = opacity < 0.01 ? '0' : opacity.toFixed(3);
        }
      }

      rafId = window.requestAnimationFrame(tick);
    };

    window.addEventListener('mousemove', onMouseMove, { passive: true });
    window.addEventListener('mousedown', onMouseDown, { passive: true });
    window.addEventListener('mouseup', onMouseUp, { passive: true });
    document.addEventListener('mouseleave', onMouseLeave);
    window.addEventListener('blur', onMouseLeave);
    rafId = window.requestAnimationFrame(tick);

    return () => {
      document.body.classList.remove('custom-cursor-active');
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mousedown', onMouseDown);
      window.removeEventListener('mouseup', onMouseUp);
      document.removeEventListener('mouseleave', onMouseLeave);
      window.removeEventListener('blur', onMouseLeave);
    };
  }, []);

  return (
    <div className={styles.layer} aria-hidden="true">
      {/* Subtle fading motion trail (only appears during movement) */}
      {Array.from({ length: TRAIL_COUNT }, (_, i) => (
        <span
          key={i}
          ref={(el) => {
            trailRefs.current[i] = el;
          }}
          className={styles.trailDot}
        />
      ))}

      <div ref={rippleHostRef} className={styles.rippleHost} />

      {/* Crisp zero-lag animated pointer */}
      <div
        ref={leadRef}
        className={styles.lead}
        data-visible="false"
        data-mode="default"
        data-pressed="false"
      >
        <div ref={tiltRef} className={styles.leadTilt}>
          {/* Classic crisp arrow pointer */}
          <svg
            className={styles.arrowSvg}
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
          >
            <path
              d="M5.5 3.2L18.2 14.4L12.1 14.9L14.9 20.6L12.5 21.7L9.7 16L5.5 19.6V3.2Z"
              className={styles.arrowPath}
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          </svg>

          {/* Morphing interactive pointer hand */}
          <svg
            className={styles.handSvg}
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
          >
            <path
              d="M9.5 3.5C9.5 2.7 10.2 2 11 2C11.8 2 12.5 2.7 12.5 3.5V10.2C12.9 9.9 13.4 9.7 14 9.7C14.7 9.7 15.3 10.1 15.7 10.6C16.1 10.4 16.5 10.3 17 10.3C18.1 10.3 19 11.2 19 12.3V15.8C19 19.1 16.5 21.5 13.3 21.5H11.5C9.3 21.5 7.4 20.1 6.6 18L4.9 13.8C4.6 13.1 5 12.3 5.7 12C6.4 11.7 7.2 12 7.6 12.7L9.5 15.6V3.5Z"
              className={styles.handPath}
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
          </svg>

          {/* Text I-beam caret */}
          <span className={styles.caret} />
        </div>
      </div>
    </div>
  );
}
