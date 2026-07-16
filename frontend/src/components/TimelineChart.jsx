import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from 'chart.js'
import { Line } from 'react-chartjs-2'

ChartJS.register(
  CategoryScale, LinearScale, PointElement, LineElement,
  Title, Tooltip, Legend, Filler
)

export default function TimelineChart({ timeline = [], height = 180 }) {
  const labels  = timeline.map(p => `${Math.floor(p.t / 60)}:${String(Math.floor(p.t % 60)).padStart(2,'0')}`)
  const scores  = timeline.map(p => p.score)
  const shorts  = timeline.map(p => p.short ?? p.score)

  const data = {
    labels,
    datasets: [
      {
        label: 'Session Focus %',
        data: scores,
        borderColor: '#22d3ee',
        backgroundColor: 'rgba(34,211,238,0.08)',
        borderWidth: 2,
        fill: true,
        tension: 0.4,
        pointRadius: 0,
        pointHoverRadius: 5,
        pointHoverBackgroundColor: '#22d3ee',
      },
      {
        label: 'Short-term Focus %',
        data: shorts,
        borderColor: '#818cf8',
        backgroundColor: 'transparent',
        borderWidth: 1.5,
        borderDash: [4, 4],
        fill: false,
        tension: 0.4,
        pointRadius: 0,
      },
    ],
  }

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 300 },
    plugins: {
      legend: {
        position: 'top',
        labels: {
          color: '#94a3b8',
          font: { size: 11, family: 'Inter' },
          boxWidth: 12,
          padding: 16,
        },
      },
      tooltip: {
        backgroundColor: '#0a1628',
        borderColor: 'rgba(34,211,238,0.3)',
        borderWidth: 1,
        titleColor: '#e2e8f0',
        bodyColor: '#94a3b8',
        cornerRadius: 8,
        callbacks: {
          label: (ctx) => ` ${ctx.dataset.label}: ${ctx.parsed.y.toFixed(1)}%`,
        },
      },
    },
    scales: {
      x: {
        ticks: { color: '#475569', font: { size: 10 }, maxTicksLimit: 10 },
        grid: { color: 'rgba(255,255,255,0.04)' },
        border: { color: 'rgba(255,255,255,0.08)' },
      },
      y: {
        min: 0,
        max: 100,
        ticks: {
          color: '#475569',
          font: { size: 10 },
          callback: (v) => `${v}%`,
        },
        grid: { color: 'rgba(255,255,255,0.04)' },
        border: { color: 'rgba(255,255,255,0.08)' },
      },
    },
  }

  if (timeline.length === 0) {
    return (
      <div className="flex items-center justify-center text-slate-500 text-sm" style={{ height }}>
        <div className="text-center">
          <div className="text-3xl mb-2">📊</div>
          <p>Start a session to see the focus timeline</p>
        </div>
      </div>
    )
  }

  return (
    <div style={{ height }}>
      <Line data={data} options={options} />
    </div>
  )
}
