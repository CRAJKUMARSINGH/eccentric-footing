// Patch 009 R1 — router host. The calculator is now a route, not the app.
//
// Hosting note (ADAPT vs patch 009): the patch served the SPA at the repo root.
// app_server.py already owns the root and eleven legacy routes (/calculator,
// /components, /automation, …), so a root SPA would collide with them until
// patch 010's deletion actually lands. The SPA is therefore hosted under the
// existing /app/ route, and the router is based at /app. In dev the Vite server
// owns the root, so the basename is '/'.
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Shell from './pages/Shell.jsx'
import Home from './pages/Home.jsx'
import FootingResultant from './pages/FootingResultant.jsx'
import Automation from './pages/Automation.jsx'
import Components from './pages/Components.jsx'
import Intake from './pages/Intake.jsx'
import NewProject from './pages/NewProject.jsx'
import Console from './pages/Console.jsx'
import PebOptimize from './pages/PebOptimize.jsx'
import PebPurlins from './pages/PebPurlins.jsx'
import PebDrawings from './pages/PebDrawings.jsx'
import PdfDrafting from './pages/PdfDrafting.jsx'
import Deploy from './pages/Deploy.jsx'
import './style.css'

const basename = import.meta.env.DEV ? '/' : '/app'

createRoot(document.getElementById('root')).render(
  <BrowserRouter basename={basename}>
    <Routes>
      <Route element={<Shell />}>
        <Route path="/" element={<Home />} />
        <Route path="/calculator" element={<FootingResultant />} />
        <Route path="/components" element={<Components />} />
        <Route path="/automation" element={<Automation />} />
        <Route path="/intake" element={<Intake />} />
        <Route path="/projects/new" element={<NewProject />} />
        <Route path="/peb/drawings" element={<PebDrawings />} />
        <Route path="/drafting/pdf" element={<PdfDrafting />} />
        <Route path="/console" element={<Console />} />
        <Route path="/peb/optimize" element={<PebOptimize />} />
        <Route path="/peb/purlins" element={<PebPurlins />} />
        <Route path="/deploy" element={<Deploy />} />
      </Route>
    </Routes>
  </BrowserRouter>,
)
