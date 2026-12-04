import { Route, Routes } from 'react-router-dom'
import { AppLayout } from './layouts/AppLayout'
import { Analyze } from './pages/Analyze'
import { History } from './pages/History'
import { Overview } from './pages/Overview'
import { Progress } from './pages/Progress'
import { Settings } from './pages/Settings'
import { Training } from './pages/Training'
import { Coach } from './pages/Coach'

function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<Overview />} />
        <Route path="/analyze" element={<Analyze />} />
        <Route path="/training" element={<Training />} />
        <Route path="/progress" element={<Progress />} />
        <Route path="/history" element={<History />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/coach" element={<Coach />} />
      </Route>
    </Routes>
  )
}

export default App
