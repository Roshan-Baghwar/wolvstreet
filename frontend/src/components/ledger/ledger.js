import { ENVIRONMENTS } from '../../content/site.js'

// The environment sequence has one group boundary: Desk, the internal
// organisation, follows the four public environments. Every list of the
// environments marks that row with this class, and the ledger
// (styles/base.css) gives it the boundary's single strong rule.
const GROUP_START = ENVIRONMENTS.find(item => item.internal)

export const ledgerRow = idOrPath => (idOrPath === GROUP_START.id || idOrPath === GROUP_START.path ? 'ws-ledger-group-start' : undefined)
