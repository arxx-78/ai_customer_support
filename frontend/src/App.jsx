import { useState, useRef, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Send, Bot, User, LogOut, MessageSquare, Plus, Sparkles } from 'lucide-react'
import './index.css'

function App() {
  const [token, setToken] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const messagesEndRef = useRef(null)

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages, isLoading])

  const handleLogin = async (e) => {
    e.preventDefault()
    try {
      // PUTHU RAILWAY URL (LOGIN)
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      })

      // 1. Check if the response is okay BEFORE parsing JSON
      if (!response.ok) {
        // Try to parse the error JSON safely, fallback if it fails
        const errorData = await response.json().catch(() => null);
        throw new Error(errorData?.detail || `Login failed with status ${response.status}`);
      }

      // 2. Safely parse the success JSON
      const data = await response.json();
      
      if (data.access_token) {
        setToken(data.access_token)
        // Add welcome message
        setMessages([{ sender: 'ai', text: "Hello! 👋 I'm your AI Customer Support assistant. How can I help you today?" }])
      } else {
        throw new Error("No access token received from server.");
      }

    } catch (err) {
      alert('Error: ' + err.message)
    }
  }

  const handleSendMessage = async (e) => {
    e.preventDefault()
    if (!input.trim() || !token) return

    const userMessage = { sender: 'user', text: input }
    setMessages(prev => [...prev, userMessage])
    setInput('')
    setIsLoading(true)

    try {
      // PUTHU RAILWAY URL (CHAT)
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ message: input })
      })
      
      // Safety check for chat as well
      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        throw new Error(errorData?.detail || `Chat failed with status ${response.status}`);
      }

      const data = await response.json()
      setMessages(prev => [...prev, { sender: 'ai', text: data.response }])
      
    } catch (err) {
      // Hide raw errors and give a polite fallback message
      setMessages(prev => [...prev, { 
        sender: 'ai', 
        text: "I'm having a little trouble connecting to my database right now. Please try asking again in a moment!" 
      }])
    } finally {
      setIsLoading(false)
    }
  }

  // --- LOGIN PAGE DESIGN ---
  if (!token) {
    return (
      <div className="min-h-screen flex bg-slate-50">
        {/* Left Side - Branding */}
        <div className="hidden lg:flex w-1/2 bg-gradient-to-br from-blue-600 via-indigo-600 to-purple-700 p-12 flex-col justify-between relative overflow-hidden">
          <div className="absolute top-0 left-0 w-full h-full bg-[url('https://www.transparenttextures.com/patterns/cubes.png')] opacity-10"></div>
          <div className="relative z-10">
            <div className="flex items-center gap-3 text-white">
              <div className="bg-white/20 p-3 rounded-xl backdrop-blur-sm">
                <Sparkles size={28} />
              </div>
              <h1 className="text-3xl font-bold tracking-tight">SupportAI</h1>
            </div>
            <p className="text-blue-100 mt-4 text-lg max-w-md leading-relaxed">
              Intelligent customer support powered by AI. Resolve queries, fetch invoices, and manage billing instantly.
            </p>
          </div>
          <div className="relative z-10 text-blue-200 text-sm">
            © 2024 SupportAI. All rights reserved.
          </div>
        </div>

        {/* Right Side - Login Form */}
        <div className="flex-1 flex items-center justify-center p-6">
          <div className="w-full max-w-md bg-white rounded-2xl shadow-xl p-8 border border-slate-100">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-slate-800">Welcome Back</h2>
              <p className="text-slate-500 mt-2">Sign in to access your dashboard</p>
            </div>
            
            {/* Auto-fill disable panna idhu dhaan main change */}
            <form onSubmit={handleLogin} className="space-y-5" autoComplete="off">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Email Address</label>
                <input
                  type="email"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-4 py-3 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all outline-none"
                  autoComplete="new-password" 
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Password</label>
                <input
                  type="password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-4 py-3 border border-slate-200 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all outline-none"
                  autoComplete="new-password" 
                  required
                />
              </div>
              <button type="submit" className="w-full bg-blue-600 text-white py-3 rounded-xl font-medium hover:bg-blue-700 active:scale-[0.98] transition-all shadow-lg shadow-blue-600/30">
                Sign In
              </button>
            </form>
          </div>
        </div>
      </div>
    )
  }

  // --- CHAT PAGE DESIGN ---
  return (
    <div className="h-screen flex bg-slate-50 overflow-hidden font-sans">
      {/* Sidebar */}
      <div className="w-64 bg-slate-900 text-slate-300 flex flex-col hidden md:flex">
        <div className="p-4 flex items-center gap-3 border-b border-slate-800">
          <div className="bg-blue-600 p-2 rounded-lg text-white">
            <Sparkles size={20} />
          </div>
          <span className="font-bold text-white text-lg">SupportAI</span>
        </div>
        
        <div className="p-4">
          <button className="w-full flex items-center gap-2 bg-slate-800 hover:bg-slate-700 text-white px-4 py-2.5 rounded-lg transition-colors border border-slate-700">
            <Plus size={18} /> New Chat
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-2 space-y-1">
          <div className="flex items-center gap-2 px-3 py-2.5 bg-slate-800 rounded-lg text-white cursor-pointer">
            <MessageSquare size={16} />
            <span className="text-sm truncate">Latest Invoice Query</span>
          </div>
        </div>

        <div className="p-4 border-t border-slate-800">
          <button onClick={() => setToken('')} className="flex items-center gap-2 text-slate-400 hover:text-white transition-colors w-full px-2 py-2">
            <LogOut size={18} /> Sign Out
          </button>
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <div className="h-16 bg-white border-b border-slate-200 flex items-center px-6 justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
            <h2 className="font-semibold text-slate-700">AI Support Agent</h2>
          </div>
          <div className="text-sm text-slate-400 md:hidden">
            <button onClick={() => setToken('')} className="text-blue-600 font-medium">Logout</button>
          </div>
        </div>

        {/* Messages Area */}
        <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-6">
          {messages.map((msg, idx) => (
            <div key={idx} className={`flex gap-4 ${msg.sender === 'user' ? 'flex-row-reverse' : ''}`}>
              {/* Avatar */}
              <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${msg.sender === 'user' ? 'bg-blue-600 text-white' : 'bg-slate-200 text-slate-600'}`}>
                {msg.sender === 'user' ? <User size={16} /> : <Bot size={16} />}
              </div>
              
              {/* Message Bubble */}
              <div className={`max-w-[75%] rounded-2xl px-5 py-3 text-sm leading-relaxed ${
                msg.sender === 'user' 
                  ? 'bg-blue-600 text-white rounded-tr-sm' 
                  : 'bg-white text-slate-700 border border-slate-200 shadow-sm rounded-tl-sm'
              }`}>
                {msg.sender === 'ai' ? (
                  <div className="prose prose-sm max-w-none prose-p:leading-relaxed prose-h3:text-blue-700 prose-h3:border-b prose-h3:pb-2 prose-h3:mb-4">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.text}
                    </ReactMarkdown>
                  </div>
                ) : (
                  msg.text
                )}
              </div>
            </div>
          ))}
          
          {/* Loading/Typing Indicator */}
          {isLoading && (
            <div className="flex gap-4">
              <div className="w-8 h-8 rounded-full bg-slate-200 text-slate-600 flex items-center justify-center shrink-0">
                <Bot size={16} />
              </div>
              <div className="bg-white border border-slate-200 rounded-2xl rounded-tl-sm px-5 py-4 shadow-sm flex items-center gap-1.5">
                <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce"></div>
                <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce [animation-delay:-0.15s]"></div>
                <div className="w-2 h-2 bg-slate-400 rounded-full animate-bounce [animation-delay:-0.3s]"></div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <div className="p-4 bg-white border-t border-slate-200 shrink-0">
          <form onSubmit={handleSendMessage} className="max-w-3xl mx-auto relative flex items-center gap-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type your message here..."
              className="flex-1 px-5 py-4 bg-slate-50 border border-slate-200 rounded-2xl focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all outline-none text-slate-700 placeholder-slate-400"
              disabled={isLoading}
            />
            <button 
              type="submit" 
              disabled={isLoading || !input.trim()}
              className="bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white p-4 rounded-2xl transition-all shadow-lg shadow-blue-600/20 active:scale-95 shrink-0"
            >
              <Send size={20} />
            </button>
          </form>
          <div className="text-center text-xs text-slate-400 mt-3">
            AI can make mistakes. Consider verifying important information.
          </div>
        </div>
      </div>
    </div>
  )
}

export default App