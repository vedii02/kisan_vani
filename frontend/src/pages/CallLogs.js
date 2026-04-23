import React, { useState, useEffect } from 'react';
import axios from 'axios';

const API_BASE = process.env.REACT_APP_API_URL || 'http://localhost:8002';

function CallLogs() {
  const [calls, setCalls] = useState([]);
  const [farmers, setFarmers] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
    // Refresh every 10 seconds
    const interval = setInterval(fetchData, 10000);
    return () => clearInterval(interval);
  }, []);

  const fetchData = async () => {
    try {
      const [callsRes, farmersRes] = await Promise.all([
        axios.get(`${API_BASE}/admin/calls`),
        axios.get(`${API_BASE}/admin/farmers`),
      ]);
      setCalls(callsRes.data.calls || []);
      setFarmers(farmersRes.data.farmers || []);
    } catch (err) {
      console.error('Error fetching data:', err);
    } finally {
      setLoading(false);
    }
  };

  const formatTime = (date) => {
    if (!date) return '—';
    return new Date(date).toLocaleString('en-IN');
  };

  const callDuration = (start, end) => {
    if (!start || !end) return '—';
    const diff = new Date(end) - new Date(start);
    const minutes = Math.floor(diff / 60000);
    const seconds = Math.floor((diff % 60000) / 1000);
    return `${minutes}m ${seconds}s`;
  };

  const getFarmerName = (farmerId) => {
    const farmer = farmers.find((f) => f.id === farmerId);
    return farmer?.name || farmer?.phone || `Farmer #${farmerId}`;
  };

  if (loading) {
    return (
      <div className="call-logs">
        <h2>📞 Call Logs</h2>
        <p>Loading...</p>
      </div>
    );
  }

  return (
    <div className="call-logs">
      <h2>📞 Call Logs</h2>
      <p>Total Calls: <strong>{calls.length}</strong></p>

      {calls.length === 0 ? (
        <p style={{ color: '#999' }}>No calls recorded yet</p>
      ) : (
        <table className="logs-table">
          <thead>
            <tr>
              <th>Call ID</th>
              <th>Farmer</th>
              <th>Call SID</th>
              <th>Started</th>
              <th>Ended</th>
              <th>Duration</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {calls.map((call) => (
              <tr key={call.id}>
                <td>#{call.id}</td>
                <td>{getFarmerName(call.farmer_id)}</td>
                <td style={{ fontSize: '12px' }}>{call.call_sid}</td>
                <td>{formatTime(call.started_at)}</td>
                <td>{formatTime(call.ended_at)}</td>
                <td>{callDuration(call.started_at, call.ended_at)}</td>
                <td>
                  <span style={{
                    color: call.ended_at ? '#28a745' : '#ffc107',
                    fontWeight: 'bold'
                  }}>
                    {call.ended_at ? '✓ Ended' : '● Active'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <button onClick={fetchData} style={{ marginTop: '20px' }}>
        🔄 Refresh
      </button>
    </div>
  );
}

export default CallLogs;
