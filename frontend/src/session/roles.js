// What the last /auth/me answer says about operator roles (IdentityRole:
// staff, mentor, admin; not hierarchical). Only the exact `admin` role opens
// the admin console: STAFF and MENTOR inherit nothing. This decides what the
// browser shows, never what it may do; the server checks ADMIN on every call.
export function isAdmin(user) {
  return Array.isArray(user?.roles) && user.roles.includes('admin')
}
