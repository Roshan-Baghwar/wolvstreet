import { Route, Routes } from 'react-router-dom'
import { ENVIRONMENTS } from '../content/site'
import SiteLayout from '../layouts/SiteLayout'
import About from '../pages/About'
import Academy from '../pages/Academy'
import AcademyEvent from '../pages/AcademyEvent'
import Access from '../pages/Access'
import EnvironmentPage from '../pages/EnvironmentPage'
import Home from '../pages/Home'
import NotFound from '../pages/NotFound'

export default function App() {
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route index element={<Home />} />
        <Route path="/academy" element={<Academy />} />
        <Route path="/academy/events/:slug" element={<AcademyEvent />} />
        {ENVIRONMENTS.filter(item => item.id !== 'academy').map(item => <Route key={item.id} path={item.path} element={<EnvironmentPage id={item.id} />} />)}
        <Route path="/about" element={<About />} />
        <Route path="/access" element={<Access />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
