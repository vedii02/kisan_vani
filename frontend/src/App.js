import React from 'react';
import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import CallLogs from './pages/CallLogs';
import Dashboard from './pages/Dashboard';
import './App.css';

function App() {
  return (
    <Router>
      <div className="App">
        <nav className="navbar">
          <div className="navbar-brand">
            <h1>🌾 Kisan AI</h1>
            <p>Voice-based Farmer Assistant</p>
          </div>
          <ul className="navbar-menu">
            <li><Link to="/">Dashboard</Link></li>
            <li><Link to="/calls">Call Logs</Link></li>
          </ul>
        </nav>

        <div className="container">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/calls" element={<CallLogs />} />
          </Routes>
        </div>
      </div>
    </Router>
  );
}

export default App;
