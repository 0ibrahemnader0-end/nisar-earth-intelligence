import '@testing-library/jest-dom';

// Polyfill ResizeObserver for JSDOM
class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

window.ResizeObserver = ResizeObserver;

// Mock window.scrollTo
window.scrollTo = (() => {}) as any;
