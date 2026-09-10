import { NavLink } from 'react-router-dom'

const links = [
  ['/admin/finance', 'Overview'],
  ['/admin/payments', 'Payments'],
  ['/admin/subscriptions', 'Subscriptions'],
  ['/admin/rewards', 'Legacy Rewards'],
]

export default function FinanceNav() {
  return <nav className="finance-subnav" aria-label="Finance sections">
    {links.map(([path, label]) => <NavLink key={path} to={path} end>{label}</NavLink>)}
  </nav>
}
