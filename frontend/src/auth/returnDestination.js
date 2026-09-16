export function returnDestination(from) {
  const path = from?.pathname
  if (typeof path !== 'string' || !/^\/admin(?:\/|$)/.test(path) || /[\\\s]/.test(path)) return '/admin'
  const known = /^\/admin\/?$|^\/admin\/(?:students|leads|cohorts|products|enrollments|evaluations|operations|sessions|finance|payments|subscriptions|rewards|archives)\/?$|^\/admin\/(?:students|sessions)\/[^/]+\/?$|^\/admin\/enrollments\/[^/]+\/evaluation\/?$/
  if (!known.test(path) || path.split('/').some(part => part === '.' || part === '..' || part.includes('%'))) return '/admin'
  return path + (from.search?.startsWith('?') ? from.search : '') + (from.hash?.startsWith('#') ? from.hash : '')
}
