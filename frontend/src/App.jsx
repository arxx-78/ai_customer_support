import { useState, useRef, useEffect, useCallback } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  Send,
  Bot,
  User,
  LogOut,
  Plus,
  Sparkles,
  Mic,
  PhoneCall,
  BarChart2,
  AlertCircle,
  Menu,
  X,
  ArrowLeft,
  Eye,
  EyeOff,
  UserPlus,
  UserCheck,
  ShieldCheck,
  Copy,
  CheckCircle2,
} from 'lucide-react'
import SpeechRecognition, { useSpeechRecognition } from 'react-speech-recognition'
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import './index.css'

const API_BASE = import.meta.env.VITE_API_BASE || ''

const WELCOME_MESSAGE = {
  sender: 'ai',
  text: "Hello! I'm your **Customer Support Assist** assistant. Ask me about invoices, payment methods (`Online` / `Cash`), customer details, or support tickets."
}

const EMPTY_PROFILE = {
  name: 'Loading...',
  email: '',
  phone: '',
  status: 'Active',
  totalInvoices: 0,
}

const EMPTY_DASHBOARD = {
  total_tickets: 0,
  open_tickets: 0,
  total_invoices: 0,
  paid_invoices: 0,
  unpaid_invoices: 0,
  unpaid_only_invoices: 0,
  overdue_invoices: 0,
  total_customers: 0,
  active_customers: 0,
  suspended_customers: 0,
  paid_customers: 0,
  unpaid_customers: 0,
  overdue_customers: 0,
  online_payments: 0,
  cash_payments: 0,
  total_collected: 0,
  total_outstanding: 0,
  my_invoices: 0,
  weekly_window_label: '',
  weekly_activity: [],
  weekly_storage_trend: [],
}

function App() {
  const [token, setToken] = useState('')
  const [authMode, setAuthMode] = useState('login')
  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [authError, setAuthError] = useState('')
  const [authSubmitting, setAuthSubmitting] = useState(false)
  const [inputsUnlocked, setInputsUnlocked] = useState(false)
  const [showPassword, setShowPassword] = useState(false)

  const [messages, setMessages] = useState([WELCOME_MESSAGE])
  const [threadId, setThreadId] = useState(null)
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [activeView, setActiveView] = useState('chat')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [voiceNotice, setVoiceNotice] = useState('')
  const [customerProfile, setCustomerProfile] = useState(EMPTY_PROFILE)
  const [dashboardStats, setDashboardStats] = useState(EMPTY_DASHBOARD)
  const [dashboardLoading, setDashboardLoading] = useState(false)
  const [invoiceRows, setInvoiceRows] = useState([])
  const [invoiceTotal, setInvoiceTotal] = useState(0)
  const [invoicePage, setInvoicePage] = useState(1)
  const [invoiceStatusFilter, setInvoiceStatusFilter] = useState('all')
  const [invoiceSearch, setInvoiceSearch] = useState('')
  const [invoicesLoading, setInvoicesLoading] = useState(false)

  // Create Account workspace state
  const [createName, setCreateName] = useState('')
  const [createEmail, setCreateEmail] = useState('')
  const [createPhone, setCreatePhone] = useState('')
  const [createPassword, setCreatePassword] = useState('')
  const [showCreatePassword, setShowCreatePassword] = useState(false)
  const [createSubmitting, setCreateSubmitting] = useState(false)
  const [createError, setCreateError] = useState('')
  const [createdAccount, setCreatedAccount] = useState(null)
  const [copiedId, setCopiedId] = useState(false)

  // Customer Page (Customer ID + Password portal) state
  const [portalCustomerId, setPortalCustomerId] = useState('')
  const [portalPassword, setPortalPassword] = useState('')
  const [showPortalPassword, setShowPortalPassword] = useState(false)
  const [portalLoading, setPortalLoading] = useState(false)
  const [portalError, setPortalError] = useState('')
  const [customerPortalData, setCustomerPortalData] = useState(null)

  const messagesEndRef = useRef(null)
  const tokenRef = useRef(token)
  tokenRef.current = token
  const activeViewRef = useRef(activeView)
  activeViewRef.current = activeView

  const navigateView = useCallback((nextView) => {
    setMobileMenuOpen(false)
    if (nextView === activeViewRef.current) return
    setActiveView(nextView)
    if (typeof window !== 'undefined' && window.history?.pushState) {
      window.history.pushState({ view: nextView, authed: true }, '', `#${nextView}`)
    }
  }, [])

  const {
    transcript,
    listening,
    resetTranscript,
    browserSupportsSpeechRecognition
  } = useSpeechRecognition()

  useEffect(() => {
    localStorage.removeItem('supportai_token')
    if (typeof window !== 'undefined' && window.location.hash) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search)
    }
  }, [])

  useEffect(() => {
    const handlePopState = (event) => {
      if (!tokenRef.current) return
      const targetView = event.state?.view || 'chat'
      if (['chat', 'admin', 'create_account', 'customer'].includes(targetView)) {
        setActiveView(targetView)
        setMobileMenuOpen(false)
      } else {
        setActiveView('chat')
      }
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])

  const handleSignOut = useCallback(() => {
    localStorage.removeItem('supportai_token')
    setToken('')
    setMessages([WELCOME_MESSAGE])
    setThreadId(null)
    setActiveView('chat')
    setInput('')
    setEmail('')
    setPassword('')
    setAuthError('')
    setInputsUnlocked(false)
    setShowPassword(false)
    setMobileMenuOpen(false)
    setVoiceNotice('')
    setCustomerProfile(EMPTY_PROFILE)
    setDashboardStats(EMPTY_DASHBOARD)
    setInvoiceRows([])
    setInvoiceTotal(0)
    setInvoicePage(1)
    setInvoiceStatusFilter('all')
    setInvoiceSearch('')
    setCreateName('')
    setCreateEmail('')
    setCreatePhone('')
    setCreatePassword('')
    setCreateError('')
    setCreatedAccount(null)
    setCopiedId(false)
    setPortalCustomerId('')
    setPortalPassword('')
    setPortalError('')
    setCustomerPortalData(null)
    if (typeof window !== 'undefined' && window.history?.replaceState) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search)
    }
  }, [])

  const fetchCustomerContext = useCallback(async (activeToken) => {
    try {
      const headers = { Authorization: `Bearer ${activeToken}` }
      const [meRes, invRes, dashRes] = await Promise.all([
        fetch(`${API_BASE}/api/customers/me`, { headers }),
        fetch(`${API_BASE}/api/invoices`, { headers }),
        fetch(`${API_BASE}/api/customers/dashboard`, { headers }),
      ])

      if (meRes.status === 401) {
        handleSignOut()
        return
      }

      if (meRes.ok) {
        const me = await meRes.json()
        const invoices = invRes.ok ? await invRes.json() : []
        if (dashRes.ok) {
          const dash = await dashRes.json()
          setDashboardStats(dash)
        }
        setCustomerProfile({
          name: me.full_name,
          email: me.email,
          phone: me.phone,
          status: me.account_status,
          totalInvoices: Array.isArray(invoices) ? invoices.length : 0,
        })
      }
    } catch {
      // Keep fallback profile if background refresh fails
    }
  }, [handleSignOut])

  const fetchDashboardSummary = useCallback(async (activeToken) => {
    setDashboardLoading(true)
    try {
      const res = await fetch(`${API_BASE}/api/customers/dashboard`, {
        headers: { Authorization: `Bearer ${activeToken}` },
      })
      if (res.status === 401) {
        handleSignOut()
        return
      }
      if (res.ok) {
        const data = await res.json()
        setDashboardStats(data)
      }
    } catch {
      // Keep previous stats on transient network failure
    } finally {
      setDashboardLoading(false)
    }
  }, [handleSignOut])

  const fetchAdminInvoices = useCallback(async (activeToken, page, statusFilter, search) => {
    setInvoicesLoading(true)
    try {
      const params = new URLSearchParams({
        page: String(page),
        page_size: '25',
        status: statusFilter,
      })
      if (search.trim()) {
        params.set('search', search.trim())
      }
      const res = await fetch(`${API_BASE}/api/customers/invoices-report?${params.toString()}`, {
        headers: { Authorization: `Bearer ${activeToken}` },
      })
      if (res.status === 401) {
        handleSignOut()
        return
      }
      if (res.ok) {
        const data = await res.json()
        setInvoiceRows(data.items || [])
        setInvoiceTotal(data.total || 0)
      }
    } catch {
      // Ignore transient failure
    } finally {
      setInvoicesLoading(false)
    }
  }, [handleSignOut])

  useEffect(() => {
    if (token) {
      fetchCustomerContext(token)
    }
  }, [token, fetchCustomerContext])

  useEffect(() => {
    if (token && activeView === 'admin') {
      fetchDashboardSummary(token)
    }
  }, [token, activeView, fetchDashboardSummary])

  useEffect(() => {
    if (token && activeView === 'admin' && customerProfile.email === 'agent@example.com') {
      fetchAdminInvoices(token, invoicePage, invoiceStatusFilter, invoiceSearch)
    }
  }, [token, activeView, customerProfile.email, invoicePage, invoiceStatusFilter, invoiceSearch, fetchAdminInvoices])

  const handleAuthSubmit = async (e) => {
    e.preventDefault()
    setAuthError('')
    setAuthSubmitting(true)

    try {
      if (authMode === 'register') {
        const regRes = await fetch(`${API_BASE}/api/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ full_name: fullName, email, phone, password }),
        })
        if (!regRes.ok) {
          const errData = await regRes.json().catch(() => null)
          throw new Error(errData?.detail?.[0]?.msg || errData?.detail || `Registration failed (${regRes.status})`)
        }
      }

      const response = await fetch(`${API_BASE}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      })
      if (!response.ok) {
        const errorData = await response.json().catch(() => null)
        throw new Error(errorData?.detail || `Login failed with status ${response.status}`)
      }
      const data = await response.json()
      if (data.access_token) {
        setToken(data.access_token)
        setMessages([WELCOME_MESSAGE])
        setThreadId(null)
        setActiveView('chat')
        if (typeof window !== 'undefined' && window.history?.pushState) {
          window.history.replaceState({ view: 'chat', authed: true }, '', '#chat')
          window.history.pushState({ view: 'chat', authed: true }, '', '#chat')
        }
      } else {
        throw new Error('No access token received from server.')
      }
    } catch (err) {
      setAuthError(err.message)
    } finally {
      setAuthSubmitting(false)
    }
  }

  const activeInputText = listening && transcript ? transcript : input

  const handleToggleListening = async () => {
    setVoiceNotice('')
    if (!browserSupportsSpeechRecognition) {
      setVoiceNotice('Voice recognition is not supported in this browser. Please use Chrome or Edge.')
      return
    }
    if (listening) {
      try {
        await SpeechRecognition.stopListening()
      } catch {
        // Ignore stop errors
      }
      if (transcript) {
        setInput(transcript)
      }
      return
    }
    try {
      resetTranscript()
      await SpeechRecognition.startListening({ continuous: true, language: 'en-US' })
    } catch {
      setVoiceNotice('Microphone access was blocked. Allow microphone permission in your browser to use voice input.')
    }
  }

  const handleNewChat = () => {
    navigateView('chat')
    setThreadId(null)
    setMessages([WELCOME_MESSAGE])
    setInput('')
    setVoiceNotice('')
    resetTranscript()
  }

  const handleWorkspaceCreateAccount = async (e) => {
    e.preventDefault()
    setCreateError('')
    setCreatedAccount(null)
    setCopiedId(false)
    setCreateSubmitting(true)
    try {
      const res = await fetch(`${API_BASE}/api/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: createName.trim(),
          email: createEmail.trim(),
          phone: createPhone.trim(),
          password: createPassword,
        }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.detail?.[0]?.msg || data?.detail || `Account creation failed (${res.status})`)
      }
      setCreatedAccount(data)
      setCreateName('')
      setCreateEmail('')
      setCreatePhone('')
      setCreatePassword('')
      if (token) {
        fetchDashboardSummary(token)
      }
    } catch (err) {
      setCreateError(err.message)
    } finally {
      setCreateSubmitting(false)
    }
  }

  const handleCustomerPortalLogin = async (e) => {
    e.preventDefault()
    setPortalError('')
    const parsedId = Number(portalCustomerId.trim())
    if (!Number.isInteger(parsedId) || parsedId <= 0) {
      setPortalError('Please enter a valid numeric Customer ID.')
      return
    }
    setPortalLoading(true)
    try {
      const res = await fetch(`${API_BASE}/api/auth/customer-login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          customer_id: parsedId,
          password: portalPassword,
        }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.detail?.[0]?.msg || data?.detail || 'Invalid Customer ID or password')
      }
      setCustomerPortalData(data)
      setPortalPassword('')
    } catch (err) {
      setPortalError(err.message)
    } finally {
      setPortalLoading(false)
    }
  }

  const sendMessageText = async (rawText, overrideToken = '') => {
    const activeToken = overrideToken || token
    const messageToSend = (rawText || '').trim()
    if (!messageToSend || !activeToken || isLoading) return

    if (listening) {
      SpeechRecognition.stopListening()
    }

    const userMessage = { sender: 'user', text: messageToSend }
    setMessages(prev => [...prev, userMessage])
    setInput('')
    setVoiceNotice('')
    resetTranscript()
    setIsLoading(true)

    try {
      const payload = threadId ? { message: messageToSend, thread_id: threadId } : { message: messageToSend }
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${activeToken}`
        },
        body: JSON.stringify(payload)
      })
      if (response.status === 401) {
        handleSignOut()
        return
      }
      if (!response.ok) {
        const errorData = await response.json().catch(() => null)
        throw new Error(errorData?.detail || `Chat failed with status ${response.status}`)
      }
      const data = await response.json()
      if (data.thread_id) {
        setThreadId(data.thread_id)
      }
      setMessages(prev => [...prev, { sender: 'ai', text: data.response }])
    } catch (err) {
      setMessages(prev => [
        ...prev,
        { sender: 'ai', text: `Sorry, I could not complete that request (${err.message}). Please try again.` }
      ])
    } finally {
      setIsLoading(false)
    }
  }

  const handleSendMessage = async (e) => {
    e.preventDefault()
    await sendMessageText(activeInputText)
  }

  const handleHumanHandoff = async (overrideToken = '') => {
    const activeToken = (typeof overrideToken === 'string' && overrideToken) ? overrideToken : token
    if (!activeToken || isLoading) return
    setIsLoading(true)
    try {
      const response = await fetch(`${API_BASE}/api/tickets`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${activeToken}`
        },
        body: JSON.stringify({
          issue_category: 'Human Handoff',
          description: `Customer ${customerProfile.email || ''} requested a human support agent from chat.`,
          priority: 'High'
        })
      })
      if (response.status === 401) {
        handleSignOut()
        return
      }
      if (!response.ok) {
        throw new Error(`Request failed (${response.status})`)
      }
      const ticket = await response.json()
      setMessages(prev => [
        ...prev,
        {
          sender: 'ai',
          text: `I've created Support Ticket **#${ticket.ticket_id}** (Priority: ${ticket.priority}) and requested a human agent for you. Our team will reach out shortly.`
        }
      ])
    } catch {
      setMessages(prev => [
        ...prev,
        { sender: 'ai', text: "I couldn't submit the human handoff ticket right now. Please try again in a moment." }
      ])
    } finally {
      setIsLoading(false)
    }
  }

  // --- HOME / LOGIN / REGISTER COVER PAGE ---
  if (!token) {
    return (
      <div
        className="min-h-[100dvh] lg:h-[100dvh] lg:overflow-hidden relative flex items-center justify-center p-4 sm:p-6 bg-slate-950 bg-cover bg-center bg-no-repeat"
        style={{ backgroundImage: "url('/support-bg.jpg')" }}
      >
        {/* Atmospheric dark gradient overlay for crisp card contrast */}
        <div className="absolute inset-0 bg-gradient-to-br from-slate-950/65 via-slate-950/45 to-indigo-950/65 pointer-events-none" />

        {/* Centered Dark Glass Login Card */}
        <div className="relative z-10 w-full max-w-[790px] bg-[#16171b]/90 backdrop-blur-xl border border-white/15 rounded-[26px] shadow-2xl shadow-black/60 p-4 sm:p-6 md:p-7 grid grid-cols-1 md:grid-cols-2 gap-5 md:gap-7 items-center">
          {/* Left 3D Robot Panel */}
          <div className="bg-[#1e2024] rounded-2xl h-44 sm:h-56 md:h-[340px] overflow-hidden border border-white/5">
            <img
              src="/ai-bot.jpg"
              alt="Customer Support Assist Bot"
              className="w-full h-full object-cover object-center select-none"
            />
          </div>

          {/* Right Minimal Auth Form */}
          <div className="w-full max-w-sm mx-auto px-1 sm:px-0">
            <div className="mb-4">
              <span className="text-xs sm:text-sm font-semibold tracking-[0.2em] text-blue-300 uppercase block">
                Customer Support Assist
              </span>
              <h2 className="text-2xl font-bold text-white mt-2">
                {authMode === 'login' ? 'Log in' : 'Sign up'}
              </h2>
            </div>

            <div className="flex items-center justify-between gap-3 mb-5">
              <button
                type="button"
                onClick={() => {
                  setAuthMode(authMode === 'login' ? 'register' : 'login')
                  setAuthError('')
                }}
                aria-label="Switch auth mode"
                className="w-8 h-8 rounded-full bg-[#24262b] hover:bg-[#2f3239] text-slate-300 flex items-center justify-center transition-colors shrink-0"
              >
                <ArrowLeft size={14} />
              </button>
              <div className="flex items-center gap-2.5 text-xs text-slate-400">
                <span>
                  {authMode === 'login' ? "Don't have an account?" : 'Already have an account?'}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode(authMode === 'login' ? 'register' : 'login')
                    setAuthError('')
                  }}
                  className="px-2.5 py-1 rounded border border-[#383b44] bg-[#202227] hover:bg-[#2a2d34] text-white font-medium transition-colors"
                >
                  {authMode === 'login' ? 'Sign Up' : 'Sign In'}
                </button>
              </div>
            </div>

            {authError && (
              <div role="alert" className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-start gap-2">
                <AlertCircle size={15} className="shrink-0 mt-0.5" />
                <span>{authError}</span>
              </div>
            )}

            <form onSubmit={handleAuthSubmit} className="space-y-3" autoComplete="off">
              {authMode === 'register' && (
                <>
                  <input
                    type="text"
                    name="support_full_name"
                    placeholder="Enter your full name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    onFocus={() => setInputsUnlocked(true)}
                    readOnly={!inputsUnlocked}
                    autoComplete="off"
                    className="w-full px-3.5 py-2.5 bg-[#202227] border border-[#2c2f37] focus:border-[#4b55f5] rounded-lg text-sm text-white placeholder-slate-500 outline-none transition-colors"
                    required
                  />
                  <input
                    type="tel"
                    name="support_contact_phone"
                    placeholder="Enter your phone number"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    onFocus={() => setInputsUnlocked(true)}
                    readOnly={!inputsUnlocked}
                    autoComplete="off"
                    className="w-full px-3.5 py-2.5 bg-[#202227] border border-[#2c2f37] focus:border-[#4b55f5] rounded-lg text-sm text-white placeholder-slate-500 outline-none transition-colors"
                    required
                  />
                </>
              )}

              <input
                type="text"
                inputMode="email"
                name="support_contact_identifier"
                placeholder="Enter your email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                onFocus={() => setInputsUnlocked(true)}
                readOnly={!inputsUnlocked}
                pattern="[^@\s]+@[^@\s]+\.[^@\s]+"
                title="Please enter a valid email address"
                className="w-full px-3.5 py-2.5 bg-[#202227] border border-[#2c2f37] focus:border-[#4b55f5] rounded-lg text-sm text-white placeholder-slate-500 outline-none transition-colors"
                autoComplete="off"
                required
              />

              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  name="support_access_secret"
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  onFocus={() => setInputsUnlocked(true)}
                  readOnly={!inputsUnlocked}
                  className="w-full pl-3.5 pr-10 py-2.5 bg-[#202227] border border-[#2c2f37] focus:border-[#4b55f5] rounded-lg text-sm text-white placeholder-slate-500 outline-none transition-colors"
                  autoComplete="new-password"
                  minLength={6}
                  maxLength={72}
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200"
                >
                  {showPassword ? <Eye size={16} /> : <EyeOff size={16} />}
                </button>
              </div>

              <button
                type="submit"
                disabled={authSubmitting}
                className="w-full mt-2 bg-[#3c45e3] hover:bg-[#4953f2] disabled:opacity-60 text-white py-2.5 rounded-lg font-medium text-sm transition-colors cursor-pointer"
              >
                {authSubmitting ? 'Please wait...' : authMode === 'login' ? 'Log In' : 'Create Account'}
              </button>
            </form>
          </div>
        </div>
      </div>
    )
  }

  const sidebarBody = (
    <>
      {/* Brand */}
      <div className="p-5 flex items-center justify-between border-b border-slate-800/80">
        <div className="flex items-center gap-3">
          <div className="bg-gradient-to-br from-blue-500 to-indigo-600 p-2 rounded-xl text-white shadow-md shadow-blue-600/30">
            <Sparkles size={20} />
          </div>
          <div>
            <span className="font-bold text-white text-sm tracking-tight block leading-tight">
              Customer Support Assist
            </span>
            <span className="text-[11px] text-slate-400">AI Support Desk</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 ring-4 ring-emerald-400/20" title="System Online" />
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation menu"
            className="md:hidden text-slate-400 hover:text-white p-1 rounded-lg"
          >
            <X size={18} />
          </button>
        </div>
      </div>

      {/* Primary Sidebar Navigation: New Conversation, Create Account, Admin Page, Customer Page, Sign Out */}
      <div className="p-4 flex-1 flex flex-col gap-2">
        <button
          type="button"
          onClick={handleNewChat}
          className="w-full flex items-center justify-center gap-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white px-4 py-2.5 rounded-xl font-medium text-sm shadow-lg shadow-blue-600/20 transition-all"
        >
          <Plus size={18} /> New Conversation
        </button>

        <button
          type="button"
          onClick={() => {
            setCreateError('')
            navigateView('create_account')
          }}
          className={`w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
            activeView === 'create_account'
              ? 'bg-slate-800 text-white border border-slate-700'
              : 'text-slate-300 hover:text-white hover:bg-slate-900'
          }`}
        >
          <UserPlus size={17} /> Create Account
        </button>

        <button
          type="button"
          onClick={() => navigateView('admin')}
          className={`w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
            activeView === 'admin'
              ? 'bg-slate-800 text-white border border-slate-700'
              : 'text-slate-300 hover:text-white hover:bg-slate-900'
          }`}
        >
          <BarChart2 size={17} /> Admin Page
        </button>

        <button
          type="button"
          onClick={() => {
            setPortalError('')
            navigateView('customer')
          }}
          className={`w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
            activeView === 'customer'
              ? 'bg-slate-800 text-white border border-slate-700'
              : 'text-slate-300 hover:text-white hover:bg-slate-900'
          }`}
        >
          <UserCheck size={17} /> Customer Page
        </button>

        <div className="mt-auto pt-4 border-t border-slate-800/80">
          <button
            type="button"
            onClick={handleSignOut}
            className="w-full flex items-center gap-2.5 text-slate-400 hover:text-red-300 hover:bg-red-500/10 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors"
          >
            <LogOut size={17} /> Sign Out
          </button>
        </div>
      </div>
    </>
  )

  // --- MAIN APP (Chat + Dashboard) ---
  return (
    <div className="h-[100dvh] flex bg-slate-100 overflow-hidden font-sans relative">
      {/* Mobile Sidebar Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 md:hidden flex">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-50 w-72 max-w-[85vw] h-full bg-slate-950 text-slate-300 flex flex-col border-r border-slate-800/80 shadow-2xl">
            {sidebarBody}
          </aside>
        </div>
      )}

      {/* Desktop Sidebar */}
      <aside className="w-72 bg-slate-950 text-slate-300 flex-col hidden md:flex border-r border-slate-800/80">
        {sidebarBody}
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 bg-slate-50">
        {/* Top Bar */}
        <header className="h-14 sm:h-16 bg-white/95 backdrop-blur-sm border-b border-slate-200/80 flex items-center px-3.5 sm:px-5 md:px-7 justify-between shrink-0">
          <div className="flex items-center gap-2.5 sm:gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="md:hidden p-2 rounded-xl bg-slate-100 text-slate-700 hover:bg-slate-200 shrink-0"
            >
              <Menu size={18} />
            </button>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="font-bold text-slate-800 text-base">
                  {activeView === 'admin'
                    ? 'Admin Page'
                    : activeView === 'create_account'
                      ? 'Create Customer Account'
                      : activeView === 'customer'
                        ? 'Customer Page'
                        : 'AI Support Agent'}
                </h2>
                <span className="inline-flex items-center gap-1.5 text-[11px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded-full">
                  <span className="w-1.5 h-1.5 bg-emerald-500 rounded-full animate-pulse" />
                  Online
                </span>
              </div>
              <p className="text-xs text-slate-400 hidden sm:block">
                {activeView === 'admin'
                  ? 'Company customer counts, paid / unpaid / overdue summary & all customer details'
                  : activeView === 'create_account'
                    ? 'Register a customer account and generate a permanent Customer ID'
                    : activeView === 'customer'
                      ? 'Authenticate with Customer ID and password to inspect customer details'
                      : 'Instant customer 360 lookup, invoice tables & ticket escalation'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {activeView !== 'chat' && (
              <button
                type="button"
                onClick={() => navigateView('chat')}
                className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 sm:px-3.5 sm:py-2 rounded-xl border border-slate-200 bg-white text-slate-700 hover:border-blue-300 hover:text-blue-600 hover:bg-blue-50/50 transition-all"
              >
                <ArrowLeft size={14} /> Back to Chat
              </button>
            )}
            {activeView === 'chat' && (
              <button
                type="button"
                onClick={handleHumanHandoff}
                disabled={isLoading}
                className="hidden sm:inline-flex items-center gap-1.5 text-xs font-medium px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-slate-700 hover:border-blue-300 hover:text-blue-600 hover:bg-blue-50/50 disabled:opacity-50 transition-all"
              >
                <PhoneCall size={14} /> Talk to Human
              </button>
            )}
            <div className="flex items-center gap-2 md:hidden">
              {activeView === 'chat' && (
                <button
                  type="button"
                  onClick={() => navigateView('admin')}
                  className="text-xs font-medium px-2.5 py-1.5 rounded-lg bg-slate-100 text-slate-700"
                >
                  Admin
                </button>
              )}
              <button
                type="button"
                onClick={handleSignOut}
                className="text-xs font-medium px-2.5 py-1.5 rounded-lg text-red-600 bg-red-50"
              >
                Logout
              </button>
            </div>
          </div>
        </header>

        {activeView === 'admin' ? (
          <div className="flex-1 p-4 sm:p-6 overflow-y-auto bg-slate-50">
            <div className="max-w-7xl mx-auto space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-2xl font-bold text-slate-900">Admin Page — Company Customers &amp; Invoices</h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Total customers present in company, Paid / Unpaid / Overdue customer counts &amp; complete customer details
                  </p>
                </div>
                {dashboardLoading && <span className="text-sm text-blue-600 font-medium">Refreshing...</span>}
              </div>

              {/* 5 Customer & Invoice Summary Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
                <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200/70">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Customers in Company</p>
                  <p className="text-3xl font-bold text-slate-900 mt-1">{dashboardStats.total_customers}</p>
                  <p className="text-xs text-slate-500 mt-1.5">
                    {dashboardStats.active_customers} Active • {dashboardStats.suspended_customers} Suspended
                  </p>
                </div>
                <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200/70">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Paid Customers</p>
                  <p className="text-3xl font-bold text-emerald-600 mt-1">{dashboardStats.paid_customers}</p>
                  <p className="text-xs text-slate-500 mt-1.5">
                    {dashboardStats.paid_invoices} Paid invoices • ${Number(dashboardStats.total_collected || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}
                  </p>
                </div>
                <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200/70">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Unpaid Customers</p>
                  <p className="text-3xl font-bold text-amber-600 mt-1">{dashboardStats.unpaid_customers}</p>
                  <p className="text-xs text-slate-500 mt-1.5">
                    {dashboardStats.unpaid_only_invoices} Pending unpaid invoices
                  </p>
                </div>
                <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200/70">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Overdue Customers</p>
                  <p className="text-3xl font-bold text-red-600 mt-1">{dashboardStats.overdue_customers}</p>
                  <p className="text-xs text-slate-500 mt-1.5">
                    {dashboardStats.overdue_invoices} Overdue invoices
                  </p>
                </div>
                <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200/70">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Stored Invoices</p>
                  <p className="text-3xl font-bold text-blue-600 mt-1">{dashboardStats.total_invoices}</p>
                  <p className="text-xs text-slate-500 mt-1.5">
                    {dashboardStats.total_tickets} Tickets ({dashboardStats.open_tickets} Open)
                  </p>
                </div>
              </div>

              {/* How Invoices Are Stored Breakdown */}
              <div className="bg-white p-5 sm:p-6 rounded-2xl shadow-sm border border-slate-200/70 space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold text-slate-800">How Invoices Are Stored</h3>
                    <p className="text-xs text-slate-500">
                      Distribution across Paid (Online vs Cash), Unpaid, Overdue &amp; Customer Account Status
                    </p>
                  </div>
                  <div className="text-xs font-semibold text-slate-600">
                    Outstanding: <span className="text-amber-600">${Number(dashboardStats.total_outstanding || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                  </div>
                </div>

                {/* Stacked Bar */}
                {dashboardStats.total_invoices > 0 && (
                  <div className="w-full h-4 rounded-full bg-slate-100 overflow-hidden flex">
                    <div
                      style={{ width: `${(dashboardStats.paid_invoices / dashboardStats.total_invoices) * 100}%` }}
                      className="bg-emerald-500 h-full"
                      title={`Paid: ${dashboardStats.paid_invoices}`}
                    />
                    <div
                      style={{ width: `${(dashboardStats.unpaid_only_invoices / dashboardStats.total_invoices) * 100}%` }}
                      className="bg-amber-400 h-full"
                      title={`Unpaid: ${dashboardStats.unpaid_only_invoices}`}
                    />
                    <div
                      style={{ width: `${(dashboardStats.overdue_invoices / dashboardStats.total_invoices) * 100}%` }}
                      className="bg-red-500 h-full"
                      title={`Overdue: ${dashboardStats.overdue_invoices}`}
                    />
                  </div>
                )}

                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-100">
                    <span className="text-emerald-700 font-medium block">Paid (Online)</span>
                    <span className="text-lg font-bold text-emerald-900">{dashboardStats.online_payments}</span>
                  </div>
                  <div className="p-3 rounded-xl bg-teal-50 border border-teal-100">
                    <span className="text-teal-700 font-medium block">Paid (Cash)</span>
                    <span className="text-lg font-bold text-teal-900">{dashboardStats.cash_payments}</span>
                  </div>
                  <div className="p-3 rounded-xl bg-amber-50 border border-amber-100">
                    <span className="text-amber-700 font-medium block">Unpaid</span>
                    <span className="text-lg font-bold text-amber-900">{dashboardStats.unpaid_only_invoices}</span>
                  </div>
                  <div className="p-3 rounded-xl bg-red-50 border border-red-100">
                    <span className="text-red-700 font-medium block">Overdue</span>
                    <span className="text-lg font-bold text-red-900">{dashboardStats.overdue_invoices}</span>
                  </div>
                  <div className="p-3 rounded-xl bg-blue-50 border border-blue-100">
                    <span className="text-blue-700 font-medium block">Active Customers</span>
                    <span className="text-lg font-bold text-blue-900">{dashboardStats.active_customers}</span>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-100 border border-slate-200">
                    <span className="text-slate-600 font-medium block">Suspended Customers</span>
                    <span className="text-lg font-bold text-slate-900">{dashboardStats.suspended_customers}</span>
                  </div>
                </div>
              </div>

              {/* Weekly Charts */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200/70">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="text-base font-semibold text-slate-800">Weekly Invoices — Present Levels</h3>
                      <p className="text-xs text-slate-500">
                        {dashboardStats.weekly_window_label || 'Latest 7 Days'} (Paid vs Unpaid &amp; Tickets)
                      </p>
                    </div>
                  </div>
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={dashboardStats.weekly_activity}>
                        <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="paid" fill="#10b981" name="Paid Invoices" radius={[6, 6, 0, 0]} />
                        <Bar dataKey="unpaid" fill="#f59e0b" name="Unpaid Invoices" radius={[6, 6, 0, 0]} />
                        <Bar dataKey="tickets" fill="#3b82f6" name="Tickets" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200/70">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="text-base font-semibold text-slate-800">Weekly Storage Trend (Last 8 Weeks)</h3>
                      <p className="text-xs text-slate-500">
                        How stored invoices are distributed across recent weeks
                      </p>
                    </div>
                  </div>
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={dashboardStats.weekly_storage_trend}>
                        <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                        <Tooltip />
                        <Legend />
                        <Bar dataKey="paid" stackId="a" fill="#10b981" name="Paid" />
                        <Bar dataKey="unpaid" stackId="a" fill="#f59e0b" name="Unpaid / Overdue" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>

              {customerProfile.email === 'agent@example.com' ? (
                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200/70">
                  <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-4">
                    <div>
                      <h3 className="text-lg font-semibold text-slate-800">All Customer Details</h3>
                      <p className="text-xs text-slate-500">
                        Showing {invoiceRows.length} of {invoiceTotal} matching customer invoice records
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <input
                        type="text"
                        value={invoiceSearch}
                        onChange={(e) => { setInvoiceSearch(e.target.value); setInvoicePage(1) }}
                        placeholder="Search name, email, or invoice #..."
                        className="px-3.5 py-2 text-sm border border-slate-200 rounded-xl outline-none focus:ring-2 focus:ring-blue-500"
                      />
                      <select
                        value={invoiceStatusFilter}
                        onChange={(e) => { setInvoiceStatusFilter(e.target.value); setInvoicePage(1) }}
                        className="px-3.5 py-2 text-sm border border-slate-200 rounded-xl bg-white outline-none focus:ring-2 focus:ring-blue-500"
                      >
                        <option value="all">All Statuses</option>
                        <option value="paid">Paid</option>
                        <option value="unpaid">Unpaid / Overdue</option>
                        <option value="overdue">Overdue Only</option>
                      </select>
                    </div>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left border-collapse">
                      <thead>
                        <tr className="border-b bg-slate-50 text-slate-600 text-xs uppercase tracking-wide">
                          <th className="py-3 px-3">Customer ID</th>
                          <th className="py-3 px-3">Customer Name</th>
                          <th className="py-3 px-3">Mobile</th>
                          <th className="py-3 px-3">Email</th>
                          <th className="py-3 px-3">Invoice #</th>
                          <th className="py-3 px-3">Date</th>
                          <th className="py-3 px-3">Due Date</th>
                          <th className="py-3 px-3">Total</th>
                          <th className="py-3 px-3">Paid</th>
                          <th className="py-3 px-3">Status</th>
                          <th className="py-3 px-3">Payment Mode</th>
                          <th className="py-3 px-3">Paid Date</th>
                        </tr>
                      </thead>
                      <tbody>
                        {invoicesLoading ? (
                          <tr>
                            <td colSpan={12} className="py-8 text-center text-slate-400">Loading customer details...</td>
                          </tr>
                        ) : invoiceRows.length === 0 ? (
                          <tr>
                            <td colSpan={12} className="py-8 text-center text-slate-400">No customer details match your filters.</td>
                          </tr>
                        ) : (
                          invoiceRows.map((row) => (
                            <tr key={row.invoice_id} className="border-b last:border-b-0 hover:bg-blue-50/40 transition-colors">
                              <td className="py-2.5 px-3 text-slate-600 font-mono text-xs">{row.customer_id}</td>
                              <td className="py-2.5 px-3 font-medium text-slate-800">{row.customer_name}</td>
                              <td className="py-2.5 px-3 text-slate-600 whitespace-nowrap">{row.customer_phone || 'N/A'}</td>
                              <td className="py-2.5 px-3 text-slate-500">{row.customer_email}</td>
                              <td className="py-2.5 px-3 font-mono text-xs whitespace-nowrap">{row.invoice_number}</td>
                              <td className="py-2.5 px-3 text-slate-500 whitespace-nowrap">
                                {row.invoice_date ? String(row.invoice_date).slice(0, 10) : 'N/A'}
                              </td>
                              <td className="py-2.5 px-3 text-slate-500 whitespace-nowrap">
                                {row.due_date ? String(row.due_date).slice(0, 10) : 'N/A'}
                              </td>
                              <td className="py-2.5 px-3 font-medium">${row.total_amount.toFixed(2)}</td>
                              <td className="py-2.5 px-3">${row.paid_amount.toFixed(2)}</td>
                              <td className="py-2.5 px-3">
                                <span className={`text-xs px-2.5 py-0.5 rounded-full font-medium ${
                                  row.invoice_status === 'Paid'
                                    ? 'bg-emerald-100 text-emerald-700'
                                    : row.invoice_status === 'Overdue'
                                      ? 'bg-red-100 text-red-700'
                                      : 'bg-amber-100 text-amber-700'
                                }`}>
                                  {row.invoice_status}
                                </span>
                              </td>
                              <td className="py-2.5 px-3 text-slate-600">{row.payment_mode || 'N/A'}</td>
                              <td className="py-2.5 px-3 text-slate-500 whitespace-nowrap">
                                {row.payment_date ? String(row.payment_date).slice(0, 10) : 'N/A'}
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                  <div className="flex items-center justify-between mt-4 text-sm text-slate-600">
                    <span>
                      Page {invoicePage} of {Math.max(1, Math.ceil(invoiceTotal / 25))}
                    </span>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        disabled={invoicePage <= 1 || invoicesLoading}
                        onClick={() => setInvoicePage((p) => Math.max(1, p - 1))}
                        className="px-3.5 py-1.5 rounded-xl border border-slate-200 disabled:opacity-50 hover:bg-slate-50"
                      >
                        Previous
                      </button>
                      <button
                        type="button"
                        disabled={invoicePage >= Math.ceil(invoiceTotal / 25) || invoicesLoading}
                        onClick={() => setInvoicePage((p) => p + 1)}
                        className="px-3.5 py-1.5 rounded-xl border border-slate-200 disabled:opacity-50 hover:bg-slate-50"
                      >
                        Next
                      </button>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200/70 text-sm text-slate-600">
                  Company-wide customer details table is restricted to the Admin/Agent account (<span className="font-mono">agent@example.com</span>). Use <strong>Customer Page</strong> to inspect an individual customer account.
                </div>
              )}
            </div>
          </div>
        ) : activeView === 'create_account' ? (
          <div className="flex-1 p-4 sm:p-6 overflow-y-auto bg-slate-50">
            <div className="max-w-xl mx-auto space-y-6 py-4">
              <div className="bg-white rounded-2xl shadow-sm border border-slate-200/80 p-6 sm:p-7 space-y-5">
                <div className="flex items-center gap-3">
                  <div className="w-11 h-11 rounded-xl bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
                    <UserPlus size={20} />
                  </div>
                  <div>
                    <h2 className="text-xl font-bold text-slate-900">Create Customer Account</h2>
                    <p className="text-xs text-slate-500">
                      Fill in customer details to generate a permanent unique Customer ID.
                    </p>
                  </div>
                </div>

                {createError && (
                  <div className="bg-red-50 border border-red-200 text-red-700 px-3.5 py-2.5 rounded-xl text-xs flex items-center gap-2">
                    <AlertCircle size={15} className="shrink-0" />
                    <span>{createError}</span>
                  </div>
                )}

                {createdAccount && (
                  <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 sm:p-5 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-emerald-800 font-semibold text-sm">
                        <CheckCircle2 size={18} className="text-emerald-600 shrink-0" />
                        <span>Customer Account Created!</span>
                      </div>
                      <span className="text-[11px] font-semibold bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full">
                        Permanent ID
                      </span>
                    </div>

                    <div className="bg-white rounded-xl border border-emerald-200 p-3.5 flex items-center justify-between gap-3">
                      <div>
                        <span className="text-[11px] uppercase tracking-wider text-slate-400 block">
                          Permanent Customer ID
                        </span>
                        <span className="text-2xl font-bold font-mono text-slate-900">
                          {createdAccount.customer_id}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          navigator.clipboard?.writeText(String(createdAccount.customer_id))
                          setCopiedId(true)
                        }}
                        className="inline-flex items-center gap-1.5 text-xs font-medium px-3 py-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50"
                      >
                        <Copy size={14} /> {copiedId ? 'Copied!' : 'Copy ID'}
                      </button>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-emerald-900">
                      <div><span className="text-emerald-700">Name:</span> {createdAccount.full_name}</div>
                      <div><span className="text-emerald-700">Mobile:</span> {createdAccount.phone}</div>
                      <div className="sm:col-span-2"><span className="text-emerald-700">Email:</span> {createdAccount.email}</div>
                    </div>

                    <p className="text-xs text-emerald-800">
                      Use Customer ID <strong className="font-mono">{createdAccount.customer_id}</strong> and the password you set on the <strong>Customer Page</strong> to open this customer&apos;s details.
                    </p>

                    <button
                      type="button"
                      onClick={() => {
                        setCustomerPortalData(null)
                        setPortalError('')
                        setPortalCustomerId(String(createdAccount.customer_id))
                        setPortalPassword('')
                        navigateView('customer')
                      }}
                      className="w-full py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold transition-colors"
                    >
                      Go to Customer Page
                    </button>
                  </div>
                )}

                <form onSubmit={handleWorkspaceCreateAccount} autoComplete="off" className="space-y-4">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                      Customer Name
                    </label>
                    <input
                      type="text"
                      required
                      name="new_customer_name"
                      autoComplete="off"
                      placeholder="Enter customer full name"
                      value={createName}
                      onChange={(e) => setCreateName(e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-800 outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                      Email Address
                    </label>
                    <input
                      type="email"
                      required
                      name="new_customer_email"
                      autoComplete="off"
                      placeholder="customer@example.com"
                      value={createEmail}
                      onChange={(e) => setCreateEmail(e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-800 outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                      Mobile Number
                    </label>
                    <input
                      type="tel"
                      required
                      name="new_customer_phone"
                      autoComplete="off"
                      placeholder="Enter mobile number"
                      value={createPhone}
                      onChange={(e) => setCreatePhone(e.target.value)}
                      className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm text-slate-800 outline-none focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                      Unique Password (min 6 characters)
                    </label>
                    <div className="relative">
                      <input
                        type={showCreatePassword ? 'text' : 'password'}
                        required
                        minLength={6}
                        name="new_customer_password"
                        autoComplete="new-password"
                        placeholder="Create customer password"
                        value={createPassword}
                        onChange={(e) => setCreatePassword(e.target.value)}
                        className="w-full px-3.5 py-2.5 pr-10 rounded-xl border border-slate-200 text-sm text-slate-800 outline-none focus:ring-2 focus:ring-blue-500"
                      />
                      <button
                        type="button"
                        onClick={() => setShowCreatePassword((p) => !p)}
                        aria-label={showCreatePassword ? 'Hide password' : 'Show password'}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                      >
                        {showCreatePassword ? <EyeOff size={16} /> : <Eye size={16} />}
                      </button>
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={createSubmitting}
                    className="w-full py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white text-sm font-semibold transition-colors"
                  >
                    {createSubmitting ? 'Creating Account...' : 'Create Account'}
                  </button>
                </form>
              </div>
            </div>
          </div>
        ) : activeView === 'customer' ? (
          <div className="flex-1 p-4 sm:p-6 overflow-y-auto bg-slate-50">
            {!customerPortalData ? (
              <div className="max-w-md mx-auto py-8">
                <div className="bg-white rounded-2xl shadow-sm border border-slate-200/80 p-6 sm:p-7 space-y-5">
                  <div className="flex items-center gap-3">
                    <div className="w-11 h-11 rounded-xl bg-indigo-50 text-indigo-600 border border-indigo-100 flex items-center justify-center shrink-0">
                      <ShieldCheck size={22} />
                    </div>
                    <div>
                      <h2 className="text-xl font-bold text-slate-900">Customer Page Login</h2>
                      <p className="text-xs text-slate-500">
                        Enter your permanent Customer ID and password to view your details.
                      </p>
                    </div>
                  </div>

                  {portalError && (
                    <div className="bg-red-50 border border-red-200 text-red-700 px-3.5 py-2.5 rounded-xl text-xs flex items-center gap-2">
                      <AlertCircle size={15} className="shrink-0" />
                      <span>{portalError}</span>
                    </div>
                  )}

                  <form onSubmit={handleCustomerPortalLogin} autoComplete="off" className="space-y-4">
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                        Customer ID
                      </label>
                      <input
                        type="text"
                        inputMode="numeric"
                        required
                        name="portal_customer_id"
                        autoComplete="off"
                        placeholder="Enter your permanent Customer ID"
                        value={portalCustomerId}
                        onChange={(e) => setPortalCustomerId(e.target.value)}
                        className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm font-mono text-slate-800 outline-none focus:ring-2 focus:ring-blue-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1.5">
                        Password
                      </label>
                      <div className="relative">
                        <input
                          type={showPortalPassword ? 'text' : 'password'}
                          required
                          name="portal_customer_password"
                          autoComplete="new-password"
                          placeholder="Enter customer password"
                          value={portalPassword}
                          onChange={(e) => setPortalPassword(e.target.value)}
                          className="w-full px-3.5 py-2.5 pr-10 rounded-xl border border-slate-200 text-sm text-slate-800 outline-none focus:ring-2 focus:ring-blue-500"
                        />
                        <button
                          type="button"
                          onClick={() => setShowPortalPassword((p) => !p)}
                          aria-label={showPortalPassword ? 'Hide password' : 'Show password'}
                          className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                        >
                          {showPortalPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                        </button>
                      </div>
                    </div>
                    <button
                      type="submit"
                      disabled={portalLoading}
                      className="w-full py-2.5 px-4 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white text-sm font-semibold transition-colors"
                    >
                      {portalLoading ? 'Verifying...' : 'View Customer Details'}
                    </button>
                  </form>
                </div>
              </div>
            ) : (
              <div className="max-w-6xl mx-auto space-y-6">
                <div className="bg-white rounded-2xl shadow-sm border border-slate-200/80 p-5 sm:p-6">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-slate-100">
                    <div>
                      <div className="flex items-center gap-2.5 flex-wrap">
                        <span className="text-xs font-mono font-bold bg-blue-50 text-blue-700 border border-blue-200 px-2.5 py-1 rounded-lg">
                          ID #{customerPortalData.customer.customer_id}
                        </span>
                        <h2 className="text-xl font-bold text-slate-900">
                          {customerPortalData.customer.full_name}
                        </h2>
                        <span className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                          customerPortalData.customer.account_status === 'Active'
                            ? 'bg-emerald-100 text-emerald-700'
                            : 'bg-slate-200 text-slate-700'
                        }`}>
                          {customerPortalData.customer.account_status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 mt-1">
                        Verified Customer Account Details
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setCustomerPortalData(null)
                        setPortalCustomerId('')
                        setPortalPassword('')
                        setPortalError('')
                      }}
                      className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 self-start sm:self-auto"
                    >
                      Switch Customer / Exit
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-5 text-sm">
                    <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
                      <span className="text-[11px] uppercase tracking-wider text-slate-400 block">Permanent ID</span>
                      <span className="font-mono font-bold text-slate-900">{customerPortalData.customer.customer_id}</span>
                    </div>
                    <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
                      <span className="text-[11px] uppercase tracking-wider text-slate-400 block">Email Address</span>
                      <span className="font-medium text-slate-800 break-all">{customerPortalData.customer.email}</span>
                    </div>
                    <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
                      <span className="text-[11px] uppercase tracking-wider text-slate-400 block">Mobile Number</span>
                      <span className="font-medium text-slate-800">{customerPortalData.customer.phone}</span>
                    </div>
                    <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-100">
                      <span className="text-[11px] uppercase tracking-wider text-slate-400 block">Created Date</span>
                      <span className="font-medium text-slate-800">
                        {String(customerPortalData.customer.created_at || '').slice(0, 10) || 'N/A'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Customer Billing Summary */}
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <div className="bg-white p-4 sm:p-5 rounded-2xl shadow-sm border border-slate-200/70">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Invoices</p>
                    <p className="text-2xl font-bold text-slate-900 mt-1">{customerPortalData.summary.total_invoices}</p>
                    <p className="text-xs text-slate-500 mt-1">
                      {customerPortalData.summary.paid_invoices} Paid • {customerPortalData.summary.unpaid_invoices + customerPortalData.summary.overdue_invoices} Pending
                    </p>
                  </div>
                  <div className="bg-white p-4 sm:p-5 rounded-2xl shadow-sm border border-slate-200/70">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Total Billed</p>
                    <p className="text-2xl font-bold text-slate-900 mt-1">
                      ${Number(customerPortalData.summary.total_amount || 0).toFixed(2)}
                    </p>
                  </div>
                  <div className="bg-white p-4 sm:p-5 rounded-2xl shadow-sm border border-slate-200/70">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Total Paid</p>
                    <p className="text-2xl font-bold text-emerald-600 mt-1">
                      ${Number(customerPortalData.summary.total_paid || 0).toFixed(2)}
                    </p>
                  </div>
                  <div className="bg-white p-4 sm:p-5 rounded-2xl shadow-sm border border-slate-200/70">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">Outstanding</p>
                    <p className="text-2xl font-bold text-amber-600 mt-1">
                      ${Number(customerPortalData.summary.total_outstanding || 0).toFixed(2)}
                    </p>
                  </div>
                </div>

                {/* Customer's Invoices Table */}
                <div className="bg-white p-5 sm:p-6 rounded-2xl shadow-sm border border-slate-200/70">
                  <h3 className="text-base font-bold text-slate-800 mb-4">Customer Invoices &amp; Payment History</h3>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm text-left border-collapse">
                      <thead>
                        <tr className="border-b bg-slate-50 text-slate-600 text-xs uppercase tracking-wide">
                          <th className="py-3 px-3">Invoice #</th>
                          <th className="py-3 px-3">Invoice Date</th>
                          <th className="py-3 px-3">Due Date</th>
                          <th className="py-3 px-3">Total Amount</th>
                          <th className="py-3 px-3">Paid Amount</th>
                          <th className="py-3 px-3">Payment Method</th>
                          <th className="py-3 px-3">Paid Date</th>
                          <th className="py-3 px-3">Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {customerPortalData.invoices.length === 0 ? (
                          <tr>
                            <td colSpan={8} className="py-8 text-center text-slate-400">
                              No invoices recorded for this customer yet.
                            </td>
                          </tr>
                        ) : (
                          customerPortalData.invoices.map((inv) => (
                            <tr key={inv.invoice_id} className="border-b last:border-b-0 hover:bg-blue-50/40">
                              <td className="py-2.5 px-3 font-mono text-xs text-slate-800">{inv.invoice_number}</td>
                              <td className="py-2.5 px-3 text-slate-600">{inv.invoice_date ? String(inv.invoice_date).slice(0, 10) : 'N/A'}</td>
                              <td className="py-2.5 px-3 text-slate-600">{inv.due_date ? String(inv.due_date).slice(0, 10) : 'N/A'}</td>
                              <td className="py-2.5 px-3 font-medium text-slate-800">${Number(inv.total_amount || 0).toFixed(2)}</td>
                              <td className="py-2.5 px-3 text-slate-700">${Number(inv.paid_amount || 0).toFixed(2)}</td>
                              <td className="py-2.5 px-3 text-slate-600">{inv.payment_mode || 'N/A'}</td>
                              <td className="py-2.5 px-3 text-slate-600">{inv.payment_date ? String(inv.payment_date).slice(0, 10) : 'N/A'}</td>
                              <td className="py-2.5 px-3">
                                <span className={`text-xs px-2.5 py-0.5 rounded-full font-medium ${
                                  inv.invoice_status === 'Paid'
                                    ? 'bg-emerald-100 text-emerald-700'
                                    : inv.invoice_status === 'Overdue'
                                      ? 'bg-red-100 text-red-700'
                                      : 'bg-amber-100 text-amber-700'
                                }`}>
                                  {inv.invoice_status}
                                </span>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <>
            {/* Chat Thread Area */}
            <div className="flex-1 overflow-y-auto px-4 md:px-8 py-6">
              <div className="max-w-4xl mx-auto space-y-6">
                {messages.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`flex gap-3.5 items-start ${msg.sender === 'user' ? 'flex-row-reverse' : ''}`}
                  >
                    <div
                      className={`w-9 h-9 rounded-2xl flex items-center justify-center shrink-0 shadow-sm ${
                        msg.sender === 'user'
                          ? 'bg-gradient-to-br from-blue-600 to-indigo-600 text-white'
                          : 'bg-white border border-slate-200 text-blue-600'
                      }`}
                    >
                      {msg.sender === 'user' ? <User size={16} /> : <Bot size={17} />}
                    </div>
                    <div
                      className={`max-w-[92%] sm:max-w-[85%] rounded-2xl px-4 sm:px-5 py-3 sm:py-3.5 text-sm leading-relaxed ${
                        msg.sender === 'user'
                          ? 'bg-gradient-to-br from-blue-600 to-indigo-600 text-white rounded-tr-sm shadow-md shadow-blue-600/15'
                          : 'bg-white text-slate-700 border border-slate-200/90 shadow-sm rounded-tl-sm'
                      }`}
                    >
                      {msg.sender === 'ai' ? (
                        <div className="prose prose-sm max-w-none overflow-x-auto prose-p:leading-relaxed prose-h3:text-blue-700 prose-h3:border-b prose-h3:border-slate-100 prose-h3:pb-2 prose-h3:mb-3">
                          <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.text}</ReactMarkdown>
                        </div>
                      ) : (
                        msg.text
                      )}
                    </div>
                  </div>
                ))}

                {isLoading && (
                  <div className="flex gap-3.5 items-start">
                    <div className="w-9 h-9 rounded-2xl bg-white border border-slate-200 text-blue-600 flex items-center justify-center shrink-0 shadow-sm">
                      <Bot size={17} />
                    </div>
                    <div className="bg-white border border-slate-200/90 rounded-2xl rounded-tl-sm px-5 py-4 shadow-sm flex items-center gap-2">
                      <div className="flex items-center gap-1.5">
                        <div className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" />
                        <div className="w-2 h-2 bg-blue-500 rounded-full animate-bounce [animation-delay:-0.15s]" />
                        <div className="w-2 h-2 bg-blue-500 rounded-full animate-bounce [animation-delay:-0.3s]" />
                      </div>
                      <span className="text-xs text-slate-400 ml-1">Fetching details...</span>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>
            </div>

            {/* Bottom Composer */}
            <div className="px-4 md:px-8 py-4 bg-white/95 backdrop-blur-sm border-t border-slate-200/80 shrink-0">
              <div className="max-w-4xl mx-auto">
                <div className="flex items-center justify-between mb-2.5">
                  <button
                    type="button"
                    onClick={handleHumanHandoff}
                    disabled={isLoading}
                    className="sm:hidden text-xs flex items-center gap-1.5 text-slate-500 hover:text-blue-600 disabled:opacity-50"
                  >
                    <PhoneCall size={13} /> Talk to Human
                  </button>
                  <div className="hidden sm:flex items-center gap-2 text-xs text-slate-400">
                    <span>Try:</span>
                    <button
                      type="button"
                      disabled={isLoading}
                      onClick={() => sendMessageText('show my latest invoice')}
                      className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 hover:text-blue-600 text-slate-600 transition-colors"
                    >
                      Latest invoice
                    </button>
                    <button
                      type="button"
                      disabled={isLoading}
                      onClick={() => sendMessageText('show my all customer details')}
                      className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 hover:text-blue-600 text-slate-600 transition-colors"
                    >
                      All customer details
                    </button>
                    <button
                      type="button"
                      disabled={isLoading}
                      onClick={() => sendMessageText('non paid list')}
                      className="px-2.5 py-1 rounded-full bg-slate-100 hover:bg-blue-50 hover:text-blue-600 text-slate-600 transition-colors"
                    >
                      Non paid list
                    </button>
                  </div>
                  {voiceNotice && (
                    <span className="text-xs font-medium text-amber-700 bg-amber-50 border border-amber-200 px-2.5 py-0.5 rounded-full">
                      {voiceNotice}
                    </span>
                  )}
                  {listening && (
                    <span className="text-xs font-medium text-red-600 flex items-center gap-1.5 animate-pulse">
                      <span className="w-2 h-2 rounded-full bg-red-500" /> Listening... Click mic to stop
                    </span>
                  )}
                </div>

                <form
                  onSubmit={handleSendMessage}
                  className="flex items-center gap-1.5 sm:gap-2 bg-slate-50 border border-slate-200 focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 focus-within:bg-white rounded-2xl p-1.5 transition-all shadow-sm"
                >
                  <input
                    type="text"
                    value={activeInputText}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder="Ask about invoices, Online/Cash payments, or details..."
                    className="flex-1 min-w-0 px-3 sm:px-4 py-2.5 sm:py-3 bg-transparent outline-none text-slate-700 placeholder-slate-400 text-sm"
                    disabled={isLoading}
                  />
                  <button
                    type="button"
                    onClick={handleToggleListening}
                    aria-label={listening ? 'Stop voice input' : 'Start voice input'}
                    title={listening ? 'Click to stop listening' : 'Click to speak'}
                    className={`p-2.5 sm:p-3 rounded-xl transition-all shrink-0 cursor-pointer ${
                      listening
                        ? 'bg-red-100 text-red-600 animate-pulse ring-2 ring-red-300'
                        : 'text-slate-500 hover:bg-slate-200/70 hover:text-slate-700'
                    }`}
                  >
                    <Mic size={19} />
                  </button>
                  <button
                    type="submit"
                    disabled={isLoading || !activeInputText.trim()}
                    aria-label="Send message"
                    className="bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 disabled:from-slate-300 disabled:to-slate-300 text-white px-3.5 sm:px-4 py-2.5 sm:py-3 rounded-xl shadow-md shadow-blue-600/20 shrink-0 transition-all"
                  >
                    <Send size={18} />
                  </button>
                </form>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  )
}

export default App
