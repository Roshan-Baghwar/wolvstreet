// Links into the application host (app.wolvstreet.com, D-02, D-40). The
// public site and the application are one build; VITE_APP_ORIGIN, set at
// build time, is the application's origin. Unset (development, and any build
// served from one origin) the link stays on the current origin. The API is
// unaffected: it is always the relative /api/v1 (D-14).
//
// Only fixed internal paths are accepted, never a value from the address bar,
// so this cannot become an open redirect.
export function appUrl(path, origin = import.meta.env?.VITE_APP_ORIGIN ?? '') {
  if (typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//') || path.includes('\\')) {
    throw new Error(`appUrl takes an internal path, not ${JSON.stringify(path)}`)
  }
  return `${origin.replace(/\/+$/, '')}${path}`
}

// True when application links leave the current origin (a full navigation).
export function isCrossOrigin(origin = import.meta.env?.VITE_APP_ORIGIN ?? '') {
  return origin !== '' && (typeof window === 'undefined' || origin.replace(/\/+$/, '') !== window.location.origin)
}
