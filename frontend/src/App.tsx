import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import { TopBar } from './components'
import Landing from './pages/Landing'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import EventDetail from './pages/EventDetail'
import Verify from './pages/Verify'

function NotFound() {
  return (
    <>
      <TopBar />
      <div className="narrow">
        <div className="empty card">
          <h3>Page not found</h3>
          <p>That link doesn't lead anywhere.</p>
          <div className="row" style={{ justifyContent: 'center' }}>
            <Link className="btn" to="/">Go home</Link>
            <Link className="btn btn-primary" to="/verify">Verify a certificate</Link>
          </div>
        </div>
      </div>
    </>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/events/:eventId" element={<EventDetail />} />
        <Route path="/verify" element={<Verify />} />
        <Route path="/verify/:certId" element={<Verify />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </BrowserRouter>
  )
}
