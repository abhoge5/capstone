import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, CircleCheck, CircleOff, Database, Network, Plus, RefreshCw, Router, Search, Server, Workflow, X } from 'lucide-react'
import { Analytics } from './Analytics'
import './styles.css'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

function AddDeviceForm({ onClose, onCreated }: { onClose: () => void, onCreated: (name: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    dialog.current?.showModal()
    return () => dialog.current?.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const device = {
      device_id: String(form.get('device_id')).trim(),
      name: String(form.get('name')).trim(),
      device_type: String(form.get('device_type')),
      ip_address: String(form.get('ip_address')).trim(),
    }
    if (!device.device_id || !device.name || !device.device_type || !device.ip_address) {
      setError('Complete all fields before adding a device.')
      return
    }
    const parts = device.ip_address.split('.')
    if (parts.length !== 4 || parts.some((part) => !/^(0|[1-9]\d{0,2})$/.test(part) || Number(part) > 255)) {
      setError('Enter a valid IPv4 address, such as 192.168.1.10.')
      return
    }
    setError('')
    setSubmitting(true)
    try {
      const response = await fetch('/devices', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(device),
      })
      if (response.status === 409) throw new Error('A device with this ID already exists.')
      if (response.status === 422) throw new Error('Check the device details and try again.')
      if (!response.ok) throw new Error('Unable to add the device. Please try again.')
      onCreated(device.name)
    } catch (reason) {
      setError(reason instanceof TypeError ? 'Unable to reach the API. Check your connection and try again.' : reason instanceof Error ? reason.message : 'Unable to add the device.')
    } finally {
      setSubmitting(false)
    }
  }

  return <dialog ref={dialog} onCancel={(event) => { if (submitting) event.preventDefault() }} onClose={onClose} aria-labelledby="add-device-title">
    <div className="dialog-heading"><div><p className="eyebrow">INVENTORY</p><h2 id="add-device-title">Add device</h2></div><button className="icon-button" type="button" onClick={onClose} disabled={submitting} aria-label="Close" title="Close"><X size={18} /></button></div>
    <form onSubmit={submit}>
      <label htmlFor="device-id">Device ID</label><input id="device-id" name="device_id" required autoFocus placeholder="e.g. RTR-106" />
      <label htmlFor="device-name">Device name</label><input id="device-name" name="name" required placeholder="e.g. Chennai-Edge-Router" />
      <label htmlFor="device-type">Device type</label><select id="device-type" name="device_type" required defaultValue=""><option value="" disabled>Select device type</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select>
      <label htmlFor="device-ip">IP address</label><input id="device-ip" name="ip_address" required inputMode="decimal" placeholder="e.g. 192.168.80.10" />
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="dialog-actions"><button className="refresh-button" type="button" onClick={onClose} disabled={submitting}>Cancel</button><button className="primary-button" type="submit" disabled={submitting}>{submitting ? 'Adding...' : 'Add device'}</button></div>
    </form>
  </dialog>
}

function App() {
  const [devices, setDevices] = useState<Device[]>([])
  const [inventory, setInventory] = useState<Device[]>([])
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [summaryState, setSummaryState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [attempt, setAttempt] = useState(0)
  const [showForm, setShowForm] = useState(false)
  const [success, setSuccess] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const hasFilters = Boolean(search || statusFilter || typeFilter)

  useEffect(() => {
    const controller = new AbortController()
    setSummaryState('loading')
    fetch('/devices', { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Unable to load devices')
        return response.json() as Promise<Device[]>
      })
      .then((data) => {
        if (!Array.isArray(data)) throw new Error('Invalid device response')
        if (!controller.signal.aborted) {
          setInventory(data)
          setSummaryState('ready')
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setSummaryState('error')
      })
    return () => controller.abort()
  }, [attempt])

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams()
    if (search) params.set('search', search)
    if (statusFilter) params.set('status', statusFilter)
    if (typeFilter) params.set('device_type', typeFilter)
    const query = params.toString()
    setState('loading')
    fetch(`/devices${query ? `?${query}` : ''}`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Unable to load devices')
        return response.json() as Promise<Device[]>
      })
      .then((data) => {
        if (!Array.isArray(data)) throw new Error('Invalid device response')
        if (!controller.signal.aborted) {
          setDevices(data)
          setState('ready')
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setState('error')
      })
    return () => controller.abort()
  }, [attempt, search, statusFilter, typeFilter])

  const online = inventory.filter((device) => device.status === 'online').length
  const offline = inventory.filter((device) => device.status === 'offline').length
  const stats = [
    { label: 'Total devices', value: inventory.length, icon: Database, tone: 'ink' },
    { label: 'Online devices', value: online, icon: CircleCheck, tone: 'green' },
    { label: 'Offline devices', value: offline, icon: CircleOff, tone: 'red' },
  ]

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand"><span className="brand-icon"><Activity size={21} strokeWidth={2.5} /></span><span>NetPulse</span></div>
        <div className="topbar-label"><span className="connection-dot" /> NETWORK OPERATIONS</div>
      </header>
      <main>
        <div className="page-heading">
          <div><p className="eyebrow">NETWORK OVERVIEW</p><h1>Device inventory</h1><p className="subtitle">A live view of your network devices.</p></div>
          <div className="heading-actions"><button className="refresh-button" onClick={() => setAttempt((value) => value + 1)} disabled={state === 'loading'} title="Refresh inventory"><RefreshCw size={16} /> Refresh</button><button className="primary-button" onClick={() => { setSuccess(''); setShowForm(true) }}><Plus size={16} /> Add Device</button></div>
        </div>
        {success && <p className="success-message" role="status">{success}</p>}
        {showForm && <AddDeviceForm onClose={() => setShowForm(false)} onCreated={(name) => { setShowForm(false); setSuccess(`${name} added successfully.`); setAttempt((value) => value + 1) }} />}
        <section className="stats" aria-label="Device summary">
          {stats.map(({ label, value, icon: Icon, tone }) => (
            <article className="stat" key={label}>
              <div className="stat-heading"><span>{label}</span><span className={`stat-icon ${tone}`}><Icon size={18} /></span></div>
              <strong>{summaryState === 'ready' ? value : '—'}</strong>
              <span className="stat-caption">{tone === 'ink' ? 'In inventory' : tone === 'green' ? 'Currently online' : 'Currently offline'}</span>
            </article>
          ))}
        </section>
        {summaryState === 'error' && <p className="summary-error" role="alert">Unable to load inventory totals. Refresh to try again.</p>}
        <Analytics refresh={attempt} />
        <section className="inventory" aria-labelledby="inventory-title">
          <div className="inventory-heading"><div><h2 id="inventory-title">All devices</h2><p>Your registered network inventory</p></div><span className="record-count">{state === 'ready' ? `${devices.length} ${devices.length === 1 ? 'device' : 'devices'}` : 'Inventory'}</span></div>
          <div className="filters" aria-label="Device filters">
            <label className="search-control"><span className="visually-hidden">Search devices</span><Search size={16} aria-hidden="true" /><input type="search" placeholder="Search by device name" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
            <label><span className="visually-hidden">Status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select></label>
            <label><span className="visually-hidden">Device type filter</span><select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}><option value="">All types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
            <button className="clear-button" disabled={!hasFilters} onClick={() => { setSearch(''); setStatusFilter(''); setTypeFilter('') }}>Clear Filters</button>
          </div>
          {state === 'loading' && <p className="state-message" role="status">Loading devices...</p>}
          {state === 'error' && <div className="state-message" role="alert"><p>Unable to load devices. Check the API connection and try again.</p><button onClick={() => setAttempt((value) => value + 1)}>Try again</button></div>}
          {state === 'ready' && devices.length === 0 && <p className="state-message">{hasFilters ? 'No devices match your filters.' : 'No devices in the inventory yet.'}</p>}
          {state === 'ready' && devices.length > 0 && <div className="table-scroll"><table>
            <thead><tr><th scope="col">Device</th><th scope="col">ID</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead>
            <tbody>{devices.map((device) => {
              const DeviceIcon = device.device_type === 'router' ? Router : device.device_type === 'switch' ? Workflow : Server
              return <tr key={device.device_id}>
                <td><div className="device-name"><span className="device-icon"><DeviceIcon size={17} /></span>{device.name}</div></td>
                <td className="device-id">{device.device_id}</td><td className="device-type">{device.device_type}</td><td className="ip-address">{device.ip_address}</td>
                <td><span className={`status ${device.status}`}><span />{device.status}</span></td>
              </tr>
            })}</tbody>
          </table></div>}
        </section>
        <footer><span><Network size={14} /> NetPulse</span><span>NETWORK INVENTORY</span></footer>
      </main>
    </div>
  )
}

createRoot(document.getElementById('root')!).render(<App />)