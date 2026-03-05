'use client'

import { useQuery } from '@tanstack/react-query'
import {
  AreaChart, Area, BarChart, Bar, LineChart, Line,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend,
} from 'recharts'
import { Database, BrainCircuit, Activity, TrendingUp, AlertCircle, CheckCircle2 } from 'lucide-react'
import { api } from '@/lib/api'

interface KPI {
  kpi_name: string
  value: number
  unit: string
  change_pct: number | null
}

interface SummaryStats {
  datasets: number
  models: number
  pipelines: number
  predictions: number
}

const MOCK_TREND_DATA = Array.from({ length: 14 }, (_, i) => ({
  date: new Date(Date.now() - (13 - i) * 86400000).toLocaleDateString('en-US', { month: 'short', day: 'numeric' }),
  predictions: Math.floor(Math.random() * 500 + 200),
  accuracy: parseFloat((Math.random() * 5 + 90).toFixed(1)),
  datasets: Math.floor(Math.random() * 10 + i * 2),
}))

const MOCK_MODEL_TYPES = [
  { type: 'Classification', count: 8, accuracy: 92.4 },
  { type: 'Regression', count: 5, accuracy: 87.1 },
  { type: 'Forecasting', count: 4, accuracy: 83.5 },
  { type: 'Clustering', count: 3, accuracy: null },
  { type: 'Anomaly', count: 2, accuracy: 91.0 },
]

function StatCard({ title, value, icon: Icon, color, subtitle }: {
  title: string; value: string | number; icon: React.ElementType
  color: string; subtitle?: string
}) {
  return (
    <div className={`bg-gray-900 border border-gray-800 rounded-xl p-5 flex items-center gap-4`}>
      <div className={`p-3 rounded-lg ${color}`}>
        <Icon className="w-6 h-6 text-white" />
      </div>
      <div>
        <p className="text-sm text-gray-400">{title}</p>
        <p className="text-2xl font-bold text-white">{value}</p>
        {subtitle && <p className="text-xs text-gray-500 mt-0.5">{subtitle}</p>}
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const { data: summary } = useQuery<SummaryStats>({
    queryKey: ['summary'],
    queryFn: () => api.get('/analytics/summary').then(r => r.data),
    refetchInterval: 30000,
  })

  const { data: kpis } = useQuery<KPI[]>({
    queryKey: ['kpis'],
    queryFn: () => api.get('/analytics/kpis').then(r => r.data),
    refetchInterval: 30000,
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Platform Overview</h1>
        <p className="text-gray-400 text-sm mt-1">Real-time analytics and AI decision intelligence</p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total Datasets"
          value={summary?.datasets ?? '—'}
          icon={Database}
          color="bg-blue-600"
          subtitle="Registered & ready"
        />
        <StatCard
          title="Trained Models"
          value={summary?.models ?? '—'}
          icon={BrainCircuit}
          color="bg-violet-600"
          subtitle="MLflow tracked"
        />
        <StatCard
          title="Pipeline Runs"
          value={summary?.pipelines ?? '—'}
          icon={Activity}
          color="bg-emerald-600"
          subtitle="Active pipelines"
        />
        <StatCard
          title="Predictions Served"
          value={summary?.predictions ?? '—'}
          icon={TrendingUp}
          color="bg-amber-600"
          subtitle="Total inferences"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Prediction Volume Trend */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-gray-200 mb-4">Prediction Volume (14 days)</h2>
          <ResponsiveContainer width="100%" height={200}>
            <AreaChart data={MOCK_TREND_DATA}>
              <defs>
                <linearGradient id="predGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6d28d9" stopOpacity={0.4} />
                  <stop offset="95%" stopColor="#6d28d9" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
              <XAxis dataKey="date" tick={{ fill: '#6b7280', fontSize: 11 }} />
              <YAxis tick={{ fill: '#6b7280', fontSize: 11 }} />
              <Tooltip contentStyle={{ background: '#111827', border: '1px solid #374151', borderRadius: 8 }} />
              <Area type="monotone" dataKey="predictions" stroke="#7c3aed" fill="url(#predGrad)" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Model Accuracy by Type */}
        <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-gray-200 mb-4">Model Performance by Type</h2>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={MOCK_MODEL_TYPES} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" horizontal={false} />
              <XAxis type="number" domain={[0, 100]} tick={{ fill: '#6b7280', fontSize: 11 }} unit="%" />
              <YAxis dataKey="type" type="category" tick={{ fill: '#9ca3af', fontSize: 11 }} width={90} />
              <Tooltip contentStyle={{ background: '#111827', border: '1px solid #374151', borderRadius: 8 }} />
              <Bar dataKey="accuracy" fill="#10b981" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Dataset Growth */}
      <div className="bg-gray-900 border border-gray-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-gray-200 mb-4">Dataset Growth & Accuracy Trend</h2>
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={MOCK_TREND_DATA}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
            <XAxis dataKey="date" tick={{ fill: '#6b7280', fontSize: 11 }} />
            <YAxis yAxisId="left" tick={{ fill: '#6b7280', fontSize: 11 }} />
            <YAxis yAxisId="right" orientation="right" domain={[80, 100]} unit="%" tick={{ fill: '#6b7280', fontSize: 11 }} />
            <Tooltip contentStyle={{ background: '#111827', border: '1px solid #374151', borderRadius: 8 }} />
            <Legend wrapperStyle={{ color: '#9ca3af', fontSize: 12 }} />
            <Line yAxisId="left" type="monotone" dataKey="datasets" stroke="#3b82f6" strokeWidth={2} dot={false} name="Datasets" />
            <Line yAxisId="right" type="monotone" dataKey="accuracy" stroke="#f59e0b" strokeWidth={2} dot={false} name="Accuracy %" />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
