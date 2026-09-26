export function returnDestination(from) {
  const path = from?.pathname
  if (typeof path !== 'string' || !/^\/admin(?:\/|$)/.test(path) || /[\\s]/.test(path)) return '/admin'
  // Allowlist of Admin routes a sign-in may return to. V2 admin screens add
  // their paths here when they are routed.
  const known = /^\/admin\/?$/
  if (!known.test(path) || path.split('/').some(part => part === '.' || part === '..' || part.includes('%'))) return '/admin'
  return path + (from.search?.startsWith('?') ? from.search : '') + (from.hash?.startsWith('#') ? from.hash : '')
}
