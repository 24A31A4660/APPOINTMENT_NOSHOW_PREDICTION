import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, fireEvent } from '@testing-library/react';
import CustomCursor from '../components/CustomCursor';

function stubMatchMedia(reduced = false, coarse = false) {
  window.matchMedia = vi.fn().mockImplementation((query: string) => ({
    matches:
      (query.includes('prefers-reduced-motion') && reduced) ||
      (query.includes('pointer: coarse') && coarse),
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));
}

describe('CustomCursor', () => {
  beforeEach(() => {
    document.body.classList.remove('custom-cursor-active');
    stubMatchMedia(false, false);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('activates custom cursor on desktop and morphs smoothly across default, pointer, text, disabled, and click states', () => {
    const { container, unmount } = render(
      <div>
        <CustomCursor />
        <div data-testid="plain">Plain</div>
        <button data-testid="btn">Click</button>
        <input data-testid="inp" type="text" />
        <button data-testid="dis" disabled>Disabled</button>
      </div>,
    );

    expect(document.body.classList.contains('custom-cursor-active')).toBe(true);
    const lead = container.querySelector('[data-mode]')!;

    fireEvent.mouseMove(container.querySelector('[data-testid="plain"]')!, { clientX: 20, clientY: 30 });
    expect(lead).toHaveAttribute('data-visible', 'true');
    expect(lead).toHaveAttribute('data-mode', 'default');

    fireEvent.mouseMove(container.querySelector('[data-testid="btn"]')!, { clientX: 40, clientY: 50 });
    expect(lead).toHaveAttribute('data-mode', 'pointer');

    fireEvent.mouseMove(container.querySelector('[data-testid="inp"]')!, { clientX: 60, clientY: 70 });
    expect(lead).toHaveAttribute('data-mode', 'text');

    fireEvent.mouseMove(container.querySelector('[data-testid="dis"]')!, { clientX: 80, clientY: 90 });
    expect(lead).toHaveAttribute('data-mode', 'disabled');

    fireEvent.mouseDown(container.querySelector('[data-testid="btn"]')!, { clientX: 45, clientY: 55 });
    expect(lead).toHaveAttribute('data-pressed', 'true');

    unmount();
    expect(document.body.classList.contains('custom-cursor-active')).toBe(false);
  });

  it('disables itself when prefers-reduced-motion is enabled', () => {
    stubMatchMedia(true, false);
    render(<CustomCursor />);
    expect(document.body.classList.contains('custom-cursor-active')).toBe(false);
  });
});
