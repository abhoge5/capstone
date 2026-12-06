import { useEffect, useState } from 'react'
import { apiRequest, ApiError } from './api'

type TypeCount = { device_type: string, online: number, offline: number }
type AlertCount = { device_id: string, name: string, alert_count: number }
type LatestAlert = { id: number, device_id: string, name: string, message: string, timestamp: string }
type DeviceAnalytics = {
  total_devices: number
  online_devices: number
  offline_devices: number
  by_type: TypeCount[]
  total_alerts: number
  alerts_per_device: AlertCount[]
  repeated_alert_devices: AlertCount[]
  latest_alerts: LatestAlert[]
}

export function Analytics({ refresh, token }: { refresh: number, token: string }) {
  const [data, setData] = useState<DeviceAnalytics | null>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [retry, setRetry] = useState(0)
  const [message, setMessage] = useState('Unable to load analytics.')

  useEffect(() => {
    const controller = new AbortController()
    setState('loading')
    apiRequest<DeviceAnalytics>('/analytics/devices', { token, signal: controller.signal })
      .then((result) => {
        if (!controller.signal.aborted) { setData(result); setState('ready') }
      })
      .catch((error: unknown) => { if (!controller.signal.aborted) { setMessage(error instanceof ApiError && error.status === 403 ? error.message : 'Unable to load analytics.'); setState('error') } })
    return () => controller.abort()
  }, [refresh, retry, token])

  if (state === 'loading') return <section className="analytics-message" aria-label="Analytics" role="status">Loading analytics...</section>
  if (state === 'error' || !data) return <section className="analytics-message" aria-label="Analytics" role="alert">{message} <button className="clear-button" onClick={() => setRetry((value) => value + 1)}>Try again</button></section>

  const deviceTypes = ['router', 'switch', 'server'].map((deviceType) =>
    data.by_type.find((item) => item.device_type === deviceType) ?? { device_type: deviceType, online: 0, offline: 0 },
  )
  const maxDevices = Math.max(1, ...deviceTypes.map((item) => item.online + item.offline))
  return <section className="analytics" aria-label="Network analytics">
    <div className="analytics-title"><div><p className="eyebrow">NETWORK HEALTH</p><h2>Analytics</h2></div><span className="record-count">LIVE DATA</span></div>
    <div className="analytics-layout">
      <section className="analytics-panel" aria-labelledby="device-analytics-title">
        <div className="analytics-panel-heading"><div><h3 id="device-analytics-title">Device analytics</h3><p>Distribution by type</p></div><div className="bar-legend"><span><i className="legend-online" /> Online</span><span><i className="legend-offline" /> Offline</span></div></div>
        {data.total_devices === 0 ? <p className="analytics-empty">No devices to display.</p> : <div className="distribution">
          {deviceTypes.map((item) => <div className="distribution-row" key={item.device_type}>
            <div className="distribution-label"><strong>{item.device_type}</strong><span>{item.online} online / {item.offline} offline</span></div>
            <div className="bar-track" role="img" aria-label={`${item.device_type}: ${item.online} online, ${item.offline} offline`}><span className="bar-online" style={{ width: `${item.online / maxDevices * 100}%` }} /><span className="bar-offline" style={{ width: `${item.offline / maxDevices * 100}%` }} /></div>
          </div>)}
        </div>}
      </section>
      <section className="analytics-panel" aria-labelledby="alert-analytics-title">
        <div className="analytics-panel-heading"><div><h3 id="alert-analytics-title">Alert analytics</h3><p>Events across your network</p></div></div>
        <div className="alert-totals"><div><strong>{data.total_alerts}</strong><span>Total alerts</span></div><div><strong>{data.repeated_alert_devices.length}</strong><span>Repeated-alert devices</span></div></div>
        <h4>Repeated alerts</h4>
        {data.repeated_alert_devices.length === 0 ? <p className="analytics-empty">No repeated alerts.</p> : <div className="alert-table-scroll"><table className="alert-table"><thead><tr><th scope="col">Device</th><th scope="col">ID</th><th scope="col">Alerts</th></tr></thead><tbody>{data.repeated_alert_devices.map((device) => <tr key={device.device_id}><td>{device.name}</td><td className="device-id">{device.device_id}</td><td>{device.alert_count}</td></tr>)}</tbody></table></div>}
      </section>
    </div>
    <div className="latest-heading"><h3>Latest alerts</h3><span>Latest per device</span></div>
    {data.latest_alerts.length === 0 ? <p className="analytics-empty latest-empty">No alerts yet.</p> : <div className="latest-list">{data.latest_alerts.map((alert) => <article className="latest-alert" key={alert.id}><div className="latest-alert-top"><strong>{alert.name}</strong><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></div><p>{alert.message}</p><span>{alert.device_id}</span></article>)}</div>}
  </section>
}