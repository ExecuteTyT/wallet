// Sentry frontend init.
//
// Disabled by default to keep the bundle hermetic without the `@sentry/react`
// dependency. To enable in prod:
//   1. pnpm add @sentry/react
//   2. Replace the body of `initSentry` with the snippet at the bottom.
//   3. Set VITE_SENTRY_DSN at build time.

export async function initSentry(): Promise<void> {
  const dsn = import.meta.env.VITE_SENTRY_DSN?.trim();
  if (!dsn) return;
  // No-op stub. See file header for prod wiring.
}

// PROD SNIPPET — uncomment after installing `@sentry/react`:
//
// import * as Sentry from "@sentry/react";
// export async function initSentry(): Promise<void> {
//   const dsn = import.meta.env.VITE_SENTRY_DSN?.trim();
//   if (!dsn) return;
//   Sentry.init({
//     dsn,
//     tracesSampleRate: 0.1,
//     environment: import.meta.env.MODE,
//   });
// }
