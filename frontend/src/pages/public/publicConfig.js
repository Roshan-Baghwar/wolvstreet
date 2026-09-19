// Provisional until the intended domain is purchased and this mailbox is verified.
export const business = {
  brand: 'WOLVSTREET',
  domain: 'wolvstreet.com',
  email: 'contact@wolvstreet.com',
  jurisdiction: 'Jharkhand, India',
  status: 'unregistered brand/project',
  phone: null,
  address: null,
  policyUpdated: '2026-09-06',
}

export const headerLinks = [
  ['/academy', 'Academy'], ['/lab', 'Lab'], ['/floor', 'Floor'], ['/mind', 'Mind'],
  ['/desk', 'Desk'],
  ['/about', 'About'], ['/faq', 'FAQ'], ['/careers', 'Careers'],
]

export const productRouteAccents = Object.freeze({
  '/academy': 'academy',
  '/lab': 'lab',
  '/floor': 'floor',
  '/mind': 'mind',
  '/desk': 'desk',
})

export function publicRouteAccent(pathname) {
  return productRouteAccents[pathname] || 'default'
}

export const footerGroups = [
  ['Brand', [['/about', 'About'], ['/careers', 'Careers'], ['/contact', 'Contact']]],
  ['Ecosystem', [['/academy', 'WOLVS Academy'], ['/lab', 'WOLVS Lab'], ['/floor', 'WOLVS Floor'], ['/mind', 'WOLVS Mind']]],
  ['Information', [['/faq', 'FAQ'], ['/contact#enquire', 'Enquire']]],
  ['Legal', [['/terms-and-conditions', 'Terms and Conditions'], ['/privacy-policy', 'Privacy Policy'], ['/refund-policy', 'Refund Policy'], ['/risk-disclosure', 'Risk Disclosure']]],
]
export const publicMetadata = {
  '/': ['WOLVSTREET - Build the trader. Strengthen the process.', 'Explore WOLVSTREET education, funded-trader preparation, the planned Floor, and WOLVS Mind.'],
  '/academy': ['WOLVS Academy — Three-month trader development', 'Build market understanding, risk discipline, and professional trading habits through a structured three-month programme.'],
  '/lab': ['WOLVS Lab — Funded Trader Preparation', 'Monthly funded-trader preparation for current Academy students and graduates. Risk systems, independent accounts, accountability and payout readiness.'],
  '/floor': ['WOLVS Floor - Guided trading. Coming soon.', 'Discover the planned WOLVS Floor environment: preparation, execution discipline, review, and accountability.'],
  '/mind': ['WOLVS Mind - Trader mindset. Coming soon.', 'Discover the planned WOLVS Mind experience: preparation, focus, reflection, and disciplined decision-making.'],
  '/desk': ['WOLVS Desk — Planned internal trading operation', 'WOLVSTREET’s planned internal proprietary trading operation for selected salaried traders working under approved risk controls.'],
  '/careers': ['Careers at WOLVSTREET — Planned openings', 'Early expressions of interest for planned Academy Instructor, Floor Manager and Desk Trader roles.'],
  '/about': ['About WOLVSTREET — Education and trader development', 'Our approach to structured learning, disciplined practice, and personal responsibility.'],
  '/contact': ['Contact WOLVSTREET — Start a conversation', 'Enquire about WOLVS Academy or WOLVS Lab, register Floor interest, or ask the WOLVSTREET team a general question.'],
  '/faq': ['WOLVSTREET FAQ — Ecosystem, careers, and risk', 'Answers about Academy, Lab, the planned Floor, WOLVS Desk, careers, independent accounts, fees and risk.'],
  '/terms-and-conditions': ['Terms and Conditions — WOLVSTREET', 'Website and service terms covering programme access, responsibilities, fees, and trading risk.'],
  '/privacy-policy': ['Privacy Policy — WOLVSTREET', 'How WOLVSTREET handles enquiry and programme information, service providers, retention, and privacy requests.'],
  '/refund-policy': ['Refund Policy — WOLVSTREET', 'Programme and optional Lab fees, independent third-party payments, and refund review.'],
  '/risk-disclosure': ['Risk Disclosure — WOLVSTREET', 'Understand trading risk, personal responsibility, and the educational nature of WOLVSTREET services.'],
}
