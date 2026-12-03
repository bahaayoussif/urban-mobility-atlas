import React, { useEffect, useState } from 'react'
import { get } from './api'
import { LineChart, Stat } from './ui'
import MapView from './MapView'

export default function App() {
  const [summary, setSummary] = useState(null)
  const [hourly, setHourly] = useState(null)
  const [zones, setZones] = useState([])
  const [flows, setFlows] = useState([])
  const [hour, setHour] = useState('')
  const [airport, setAirport] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    get('/summary').then(setSummary).catch((e) => setError(e.message))
    get('/hourly').then(setHourly)
  }, [])
  useEffect(() => { get(`/zones${hour === '' ? '' : `?hour=${hour}`}`).then((r) => setZones(r.zones)) }, [hour])
  useEffect(() => { get(`/flows?top=12&airport_only=${airport}`).then((r) => setFlows(r.flows)) }, [airport])

  const max = Math.max(...zones.map((z) => z.pickups), 1)
  const points = zones.map((z) => ({
    lat: z.lat, lon: z.lon, radius: 3 + 13 * Math.sqrt(z.pickups / max),
    label: `${z.zone}: ${z.pickups.toLocaleString()} pickups, ${z.dropoffs.toLocaleString()} drop-offs`,
  }))

  return (
    <div className="page">
      <h1>Urban Mobility Atlas</h1>
      <p className="sub">Where and when taxi trips start. Circle size shows pickups per zone.</p>
      {summary?.is_sample && <p className="banner">Invented sample trips between fictional zones. See the README to load real NYC taxi data.</p>}
      {error && <p className="error">{error}</p>}
      {summary && (
        <div className="card row">
          <Stat label={`Trips, ${summary.from} to ${summary.to}`} value={summary.trips.toLocaleString()} />
          <Stat label="Median distance (miles)" value={summary.median_distance.toFixed(1)} />
          <Stat label="Median fare" value={`$${summary.median_fare.toFixed(2)}`} />
          <Stat label="Busiest hour" value={`${summary.busiest_hour}:00`} />
        </div>
      )}
      <div className="card">
        <label>Hour of day <select value={hour} onChange={(e) => setHour(e.target.value)}>
          <option value="">All day</option>
          {[...Array(24).keys()].map((h) => <option key={h} value={h}>{h}:00</option>)}
        </select></label>
        <MapView points={points} center={[40.73, -73.94]} zoom={11} fit={false} />
      </div>
      <div className="grid">
        <div className="card"><h2>Average trips per hour</h2>
          {hourly && <LineChart series={[{ name: 'Weekday', points: hourly.weekday }, { name: 'Weekend', points: hourly.weekend }]} yLabel="Trips per hour" />}
        </div>
        <div className="card">
          <h2>Busiest routes</h2>
          <label><input type="checkbox" checked={airport} onChange={(e) => setAirport(e.target.checked)} /> Airport trips only</label>
          <table>
            <thead><tr><th>From</th><th>To</th><th className="num">Trips</th><th className="num">Median fare</th></tr></thead>
            <tbody>{flows.map((f, i) => (
              <tr key={i}><td>{f.origin}</td><td>{f.destination}</td><td className="num">{f.trips.toLocaleString()}</td><td className="num">${f.median_fare.toFixed(2)}</td></tr>
            ))}</tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
