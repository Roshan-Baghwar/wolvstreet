// Lab remains a generic lead in the existing API; the message preserves context.
export const labLeadPrefix = '[WOLVS Lab enquiry]\n'
export function publicLeadContext(interest, message, careerLabel = '') {
  const prefix = interest === 'career' ? `[Career: ${careerLabel}]\n` : interest === 'lab' ? labLeadPrefix : ''
  if (prefix) return { interested_in: null, message: prefix + (message || '') }
  return { interested_in: interest || null, message: message || null }
}
