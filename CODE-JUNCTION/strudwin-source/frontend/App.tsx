/** @jsxRuntime automatic */
/* eslint-disable react-perf/jsx-no-new-object-as-prop */

import { Routes, Route } from 'react-router-dom'
import StrudwinApp from './pages/StrudwinApp'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<StrudwinApp />} />
      <Route path="*" element={<StrudwinApp />} />
    </Routes>
  )
}
/* eslint-enable react-perf/jsx-no-new-object-as-prop */
