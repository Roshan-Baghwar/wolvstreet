import { business } from './publicConfig'
import { academyFaqs } from './academyContent'
import { labFaqs } from './labContent'
import { deskFaqs } from './deskContent'
import { careersFaqs } from './careersContent'

export const faqGroups = [
  ['WOLVS Academy', [
    ['Who is Academy for?', 'Academy is for beginners seeking foundations, self-taught traders with fragmented knowledge, and learners who want to develop risk discipline and a repeatable process. Ask us about suitability before enrolling.'],
    ['What is the focus of the programme?', 'The three-month programme covers financial-market fundamentals, Forex market structure, CFDs and leveraged products, XAU/USD analysis and trading, Futures markets, risk management, position sizing, trading psychology and funded-account program rules. Education is not a promise of trading results.'],
  ]],
  ['Programme duration and access', [
    ['How long is Academy?', 'Academy is a three-month programme. The programme fee covers the full three-month course. Confirm the applicable schedule and access arrangements with the team before enrolling.'],
  ]],
  ['Fees and payments', [
    ['Where can I confirm the course fee?', 'Contact the team for the applicable programme fee, payment arrangements, and any taxes before making a payment. No exact fee is published on this website.'],
    ['Does leaving early reduce the fee?', 'Early withdrawal or completion does not automatically reduce the full programme fee or create a partial refund. Payment issues and refund requests are reviewed under the Refund Policy and applicable law.'],
  ]],
  ['Academy, independent accounts and rewards', academyFaqs],
  ['WOLVS Lab', labFaqs],
  ['WOLVS Floor', [
    ['Is the Floor available now?', 'WOLVS Floor is Coming Soon. It is a planned guided-trading environment, not an operating service being offered for immediate access. Registering interest does not reserve a place or confirm a launch date.'],
    ['Who controls the trading account?', 'Traders remain responsible for their own accounts, capital, entries, exits, and decisions. The planned Floor is not pooled investing, custody, account management, or blind trade copying.'],
  ]],
  ['WOLVS Desk', deskFaqs],
  ['Careers', careersFaqs],
  ['Trading risk', [
    ['Are results, funding, or employment guaranteed?', 'No. WOLVSTREET does not guarantee profits, income, employment, funding, evaluation success, or rewards. Trading involves substantial risk, and leverage can magnify losses.'],
  ]],
  ['Contact and enquiries', [
    ['How do I contact the team?', `Use the Enquire form for Academy, Lab, Floor, or general questions, and the Careers form for planned roles. The listed email is ${business.email}. Please avoid including account passwords, payment-card details, or sensitive documents in an enquiry.`],
  ]],
]
