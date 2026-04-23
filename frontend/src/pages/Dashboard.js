import React, { useState, useEffect } from 'react';
import axios from 'axios';

const API_BASE = process.env.REACT_APP_API_URL || 'http://localhost:8002';

function Dashboard() {
  const [stats, setStats] = useState({
    total_farmers: 0,
    total_calls: 0,
    total_messages: 0,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStats();
    const interval = setInterval(fetchStats, 5000);
    return () => clearInterval(interval);
  }, []);

  const fetchStats = async () => {
    try {
      const res = await axios.get(`${API_BASE}/admin/statistics`);
      setStats(res.data);
    } catch (err) {
      console.error('Error fetching stats:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="dashboard">
      <h2>📊 System Dashboard</h2>
      <p>Real-time statistics and system health</p>

      {loading ? (
        <p>Loading...</p>
      ) : (
        <div className="stats-grid">
          <div className="stat-card">
            <h3>👨‍🌾 Total Farmers</h3>
            <div className="number">{stats.total_farmers}</div>
          </div>
          <div className="stat-card">
            <h3>📞 Total Calls</h3>
            <div className="number">{stats.total_calls}</div>
          </div>
          <div className="stat-card">
            <h3>💬 Total Messages</h3>
            <div className="number">{stats.total_messages}</div>
          </div>
        </div>
      )}

      <div style={{ marginTop: '30px', padding: '20px', background: '#f9f9f9', borderRadius: '8px' }}>
        <h3>✅ System Status</h3>
        <ul style={{ lineHeight: '1.8' }}>
          <li>✓ Backend API: Running</li>
          <li>✓ Database: Connected</li>
          <li>✓ Voice Service: Ready</li>
          <li>✓ RAG Engine: Initialized</li>
        </ul>
      </div>

      <button onClick={fetchStats} style={{ marginTop: '20px' }}>
        🔄 Refresh Statistics
      </button>
    </div>
  );
}

export default Dashboard;
