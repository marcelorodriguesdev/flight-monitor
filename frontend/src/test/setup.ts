import "@testing-library/jest-dom/vitest";

// Recharts (ResponsiveContainer) precisa de ResizeObserver no jsdom.
class RO {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver = globalThis.ResizeObserver ?? (RO as unknown as typeof ResizeObserver);
