
import { NavLink, Routes, Route, Navigate } from 'react-router-dom'
import {
  LayoutDashboard,
  Clock,
  FunctionSquare,
  Activity,
  GitBranch
} from 'lucide-react'

import './App.css'
import Dashboard from './pages/Dashboard'
import Sessions from './pages/Sessions'
import SessionDetails from './pages/SessionDetails'
import Functions from './pages/Functions'
import AsyncTasks from './pages/AsyncTasks'
import Threads from './pages/Threads'

function App() {
  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand">
          <Activity size={28} />
          <div>
            <h2>TachyonPulse</h2>
            <span>PERFORMANCE PROFILER</span>
          </div>
        </div>

        <nav className="nav-menu">
          <NavLink to="/" end className="nav-link">
            <LayoutDashboard size={19} />
            Dashboard
          </NavLink>

          <NavLink to="/sessions" className="nav-link">
            <Clock size={19} />
            Sessions
          </NavLink>

          <NavLink to="/functions" className="nav-link">
            <FunctionSquare size={19} />
            Functions
          </NavLink>

          <NavLink to="/async" className="nav-link">
            <Activity size={19} />
            Async Tasks
          </NavLink>

          <NavLink to="/threads" className="nav-link">
            <GitBranch size={19} />
            Threads
          </NavLink>
        </nav>

        <div className="sidebar-footer">
          <span>System Status</span>
          <p>Monitor your application performance.</p>
        </div>
      </aside>

      <main className="main-content">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/sessions" element={<Sessions />} />
          <Route path="/sessions/:sessionId" element={<SessionDetails />} />
          <Route path="/functions" element={<Functions />} />
          <Route path="/async" element={<AsyncTasks />} />
          <Route path="/threads" element={<Threads />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
