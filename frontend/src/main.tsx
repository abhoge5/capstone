import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, CircleCheck, CircleOff, Database, LogOut, Network, Plus, RefreshCw, Router, Search, Server, Workflow, X } from 'lucide-react'
import { Analytics } from './Analytics'
import { ApiError, apiRequest } from './api'
import { AuthProvider, useAuth } from './AuthContext'
import { LoginPage } from './LoginPage'
import './styles.css'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

function AddDeviceForm({ token, onClose, onCreated }: { token: string, onClose: () => void, onCreated: (name: string) => void }) {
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
      await apiRequest<Device>('/devices', { token, method: 'POST', body: device })
      onCreated(device.name)
    } catch (reason) {
      setError(reason instanceof ApiError && reason.status === 409 ? 'A device with this ID already exists.' : reason instanceof ApiError && reason.status === 422 ? 'Check the device details and try again.' : reason instanceof ApiError && reason.status === 403 ? reason.message : 'Unable to add the device. Check your connection and try again.')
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

function Dashboard() {
  const { session, logout } = useAuth()
  const { token, user } = session!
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
  const [listError, setListError] = useState('Unable to load devices. Check the API connection and try again.')
  const [statusError, setStatusError] = useState('')
  const [updating, setUpdating] = useState<string | null>(null)
  const hasFilters = Boolean(search || statusFilter || typeFilter)

  useEffect(() => {
    const controller = new AbortController()
    setSummaryState('loading')
    apiRequest<Device[]>('/devices', { token, signal: controller.signal })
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
  }, [attempt, token])

  useEffect(() => {
    const controller = new AbortController()
    const params = new URLSearchParams()
    if (search) params.set('search', search)
    if (statusFilter) params.set('status', statusFilter)
    if (typeFilter) params.set('device_type', typeFilter)
    const query = params.toString()
    setState('loading')
    apiRequest<Device[]>(`/devices${query ? `?${query}` : ''}`, { token, signal: controller.signal })
      .then((data) => {
        if (!Array.isArray(data)) throw new Error('Invalid device response')
        if (!controller.signal.aborted) {
          setDevices(data)
          setState('ready')
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) { setListError(error instanceof ApiError && error.status === 403 ? error.message : 'Unable to load devices. Check the API connection and try again.'); setState('error') }
      })
    return () => controller.abort()
  }, [attempt, search, statusFilter, typeFilter, token])

  async function updateStatus(device: Device, status: Device['status']) {
    setStatusError('')
    setUpdating(device.device_id)
    try {
      await apiRequest<Device>(`/devices/${encodeURIComponent(device.device_id)}/status`, { token, method: 'PATCH', body: { status } })
      setAttempt((value) => value + 1)
    } catch (error) {
      setStatusError(error instanceof ApiError && error.status === 403 ? error.message : 'Unable to update device status. Please try again.')
    } finally { setUpdating(null) }
  }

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
        <div className="user-menu"><span className="user-name">{user.username}</span><span className="user-role">{user.role}</span><button className="icon-button" onClick={logout} title="Log out" aria-label="Log out"><LogOut size={18} /></button></div>
      </header>
      <main>
        <div className="page-heading">
          <div><p className="eyebrow">NETWORK OVERVIEW</p><h1>Device inventory</h1><p className="subtitle">A live view of your network devices.</p></div>
          <div className="heading-actions"><button className="refresh-button" onClick={() => setAttempt((value) => value + 1)} disabled={state === 'loading'} title="Refresh inventory"><RefreshCw size={16} /> Refresh</button>{user.role === 'admin' && <button className="primary-button" onClick={() => { setSuccess(''); setShowForm(true) }}><Plus size={16} /> Add Device</button>}</div>
        </div>
        {success && <p className="success-message" role="status">{success}</p>}
        {showForm && user.role === 'admin' && <AddDeviceForm token={token} onClose={() => setShowForm(false)} onCreated={(name) => { setShowForm(false); setSuccess(`${name} added successfully.`); setAttempt((value) => value + 1) }} />}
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
        <Analytics refresh={attempt} token={token} />
        <section className="inventory" aria-labelledby="inventory-title">
          <div className="inventory-heading"><div><h2 id="inventory-title">All devices</h2><p>Your registered network inventory</p></div><span className="record-count">{state === 'ready' ? `${devices.length} ${devices.length === 1 ? 'device' : 'devices'}` : 'Inventory'}</span></div>
          <div className="filters" aria-label="Device filters">
            <label className="search-control"><span className="visually-hidden">Search devices</span><Search size={16} aria-hidden="true" /><input type="search" placeholder="Search by device name" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
            <label><span className="visually-hidden">Status</span><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select></label>
            <label><span className="visually-hidden">Device type filter</span><select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}><option value="">All types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
            <button className="clear-button" disabled={!hasFilters} onClick={() => { setSearch(''); setStatusFilter(''); setTypeFilter('') }}>Clear Filters</button>
          </div>
          {state === 'loading' && <p className="state-message" role="status">Loading devices...</p>}
          {statusError && <p className="summary-error" role="alert">{statusError}</p>}
          {state === 'error' && <div className="state-message" role="alert"><p>{listError}</p><button onClick={() => setAttempt((value) => value + 1)}>Try again</button></div>}
          {state === 'ready' && devices.length === 0 && <p className="state-message">{hasFilters ? 'No devices match your filters.' : 'No devices in the inventory yet.'}</p>}
          {state === 'ready' && devices.length > 0 && <div className="table-scroll"><table>
            <thead><tr><th scope="col">Device</th><th scope="col">ID</th><th scope="col">Type</th><th scope="col">IP address</th><th scope="col">Status</th></tr></thead>
            <tbody>{devices.map((device) => {
              const DeviceIcon = device.device_type === 'router' ? Router : device.device_type === 'switch' ? Workflow : Server
              return <tr key={device.device_id}>
                <td><div className="device-name"><span className="device-icon"><DeviceIcon size={17} /></span>{device.name}</div></td>
                <td className="device-id">{device.device_id}</td><td className="device-type">{device.device_type}</td><td className="ip-address">{device.ip_address}</td>
                <td>{user.role === 'admin' ? <select className={`status-select ${device.status}`} aria-label={`Status for ${device.name}`} value={device.status} disabled={updating !== null} onChange={(event) => updateStatus(device, event.target.value as Device['status'])}><option value="online">Online</option><option value="offline">Offline</option></select> : <span className={`status ${device.status}`}><span />{device.status}</span>}</td>
              </tr>
            })}</tbody>
          </table></div>}
        </section>
        <footer><span><Network size={14} /> NetPulse</span><span>NETWORK INVENTORY</span></footer>
      </main>
    </div>
  )
}

function App() {
  const { session } = useAuth()
  return session ? <Dashboard key={session.token} /> : <LoginPage />
}

createRoot(document.getElementById('root')!).render(<AuthProvider><App /></AuthProvider>)