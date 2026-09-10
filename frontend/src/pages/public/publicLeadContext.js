export const labLeadPrefix = '[WOLVS Lab enquiry]\n'
export function publicLeadContext(interest, message, careerLabel = '') {
  const prefix = interest === 'career' ? `[Career: ${careerLabel}]\n` : interest === 'lab' ? labLeadPrefix : ''
  if (interest === 'career') return { interested_in: null, message: prefix + (message || '') }
  if (interest === 'lab') return { interested_in: 'lab', message: prefix + (message || '') }
  return { interested_in: interest || null, message: message || null }
}
