// Links between the two hosts of one build (D-02, D-40): the public site and
// the application (app.wolvstreet.com). Each host's origin is set at build
// time: VITE_APP_ORIGIN for the application, VITE_SITE_ORIGIN for the public
// site. Unset (development, and any build served from one origin) a link
// stays on the current origin. The API is unaffected: it is always the
// relative /api/v1 (D-14).
//
// Only fixed internal paths are accepted, never a value from the address bar,
// so these cannot become open redirects.
function join(path, origin) {
  if (typeof path !== 'string' || !path.startsWith('/') || path.startsWith('//') || path.includes('\\')) {
    throw new Error(`appUrl takes an internal path, not ${JSON.stringify(path)}`)
  }
  return `${origin.replace(/\/+$/, '')}${path}`
}

function leaves(origin) {
  return origin !== '' && (typeof window === 'undefined' || origin.replace(/\/+$/, '') !== window.location.origin)
}

// A link into the application host.
export function appUrl(path, origin = import.meta.env?.VITE_APP_ORIGIN ?? '') {
  return join(path, origin)
}

// True when application links leave the current origin (a full navigation).
export function isCrossOrigin(origin = import.meta.env?.VITE_APP_ORIGIN ?? '') {
  return leaves(origin)
}

// A link back to the public site, from the application host.
export function siteUrl(path, origin = import.meta.env?.VITE_SITE_ORIGIN ?? '') {
  return join(path, origin)
}

// True when public-site links leave the current origin.
export function isSiteCrossOrigin(origin = import.meta.env?.VITE_SITE_ORIGIN ?? '') {
  return leaves(origin)
}
