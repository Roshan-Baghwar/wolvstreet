// The application host's Access screen (Issue #106): sign-in and WOLVSTREET
// ID creation, the only application pages on the C3 ink plane.
export const SIGN_IN_PATH = '/auth/sign-in'
export const CREATE_ID_PATH = '/auth/register'
export const ACCESS_PATHS = Object.freeze([SIGN_IN_PATH, CREATE_ID_PATH])

export const isAccessPath = pathname => ACCESS_PATHS.includes(pathname)
