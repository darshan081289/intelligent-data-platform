'use client'

import { Bell, LogOut, Search, User } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import { api } from '@/lib/api'
import toast from 'react-hot-toast'

export function TopBar() {
  const [nlQuery, setNlQuery] = useState('')
  const [loading, setLoading] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)
  const router = useRouter()

  const handleLogout = () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    router.push('/login')
  }

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false)
      }
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const handleNLQuery = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!nlQuery.trim()) return
    setLoading(true)
    try {
      const { data } = await api.post('/analytics/nl-query', { question: nlQuery })
      toast.success(`Answer: ${data.answer?.slice(0, 120)}...`, { duration: 6000 })
      setNlQuery('')
    } catch {
      toast.error('Query failed. Check API connection.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <header className="h-14 bg-gray-900 border-b border-gray-800 flex items-center justify-between px-5 shrink-0">
      {/* Natural language search */}
      <form onSubmit={handleNLQuery} className="flex-1 max-w-lg">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" />
          <input
            type="text"
            value={nlQuery}
            onChange={(e) => setNlQuery(e.target.value)}
            placeholder='Ask anything e.g. "show revenue forecast next quarter"'
            className="w-full pl-9 pr-4 py-1.5 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-200 placeholder-gray-500 focus:outline-none focus:border-violet-500"
            disabled={loading}
          />
        </div>
      </form>

      {/* Right actions */}
      <div className="flex items-center gap-3 ml-4">
        <button className="relative p-1.5 text-gray-400 hover:text-gray-200 transition-colors">
          <Bell className="w-5 h-5" />
          <span className="absolute top-0 right-0 w-2 h-2 bg-red-500 rounded-full" />
        </button>
        <div className="relative flex items-center gap-2 pl-3 border-l border-gray-700" ref={menuRef}>
          <button
            onClick={() => setMenuOpen(o => !o)}
            className="flex items-center gap-2 hover:opacity-80 transition-opacity"
          >
            <div className="w-7 h-7 rounded-full bg-violet-700 flex items-center justify-center">
              <User className="w-4 h-4 text-white" />
            </div>
            <span className="text-xs text-gray-300">Admin</span>
          </button>

          {menuOpen && (
            <div className="absolute right-0 top-10 w-36 bg-gray-800 border border-gray-700 rounded-lg shadow-xl z-50 py-1">
              <button
                onClick={handleLogout}
                className="w-full flex items-center gap-2 px-3 py-2 text-sm text-gray-300 hover:bg-gray-700 hover:text-white transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Log out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
