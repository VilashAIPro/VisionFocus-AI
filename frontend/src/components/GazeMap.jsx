import { useRef, useEffect } from 'react'
import { motion } from 'framer-motion'

const GRID = 20  // cells in each direction
const DIRECTIONS = {
  center: { x: 10, y: 10 },
  left:   { x: 3,  y: 10 },
  right:  { x: 17, y: 10 },
  up:     { x: 10, y: 3  },
  down:   { x: 10, y: 17 },
  away:   { x: 10, y: 10 },
}

export default function GazeMap({ gazeDirection = 'center', irisX = 0.5, irisY = 0.5 }) {
  const canvasRef = useRef(null)
  const heatmapRef = useRef(Array(GRID * GRID).fill(0))

  // Map iris position to grid cell
  const gridX = Math.min(GRID - 1, Math.floor(irisX * GRID))
  const gridY = Math.min(GRID - 1, Math.floor(irisY * GRID))

  useEffect(() => {
    const idx = gridY * GRID + gridX
    const hm = heatmapRef.current
    hm[idx] = Math.min(hm[idx] + 2, 100)
    // Decay all cells slowly
    for (let i = 0; i < hm.length; i++) {
      hm[i] = Math.max(0, hm[i] - 0.1)
    }

    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    const w = canvas.width
    const h = canvas.height
    const cw = w / GRID
    const ch = h / GRID

    ctx.clearRect(0, 0, w, h)

    // Draw heatmap cells
    hm.forEach((val, i) => {
      if (val < 1) return
      const col = i % GRID
      const row = Math.floor(i / GRID)
      const alpha = val / 100
      const x = col * cw
      const y = row * ch
      const gradient = ctx.createRadialGradient(x + cw/2, y + ch/2, 0, x + cw/2, y + ch/2, Math.max(cw, ch))
      gradient.addColorStop(0, `rgba(34,211,238,${alpha * 0.6})`)
      gradient.addColorStop(1, `rgba(34,211,238,0)`)
      ctx.fillStyle = gradient
      ctx.fillRect(x - cw, y - ch, cw * 3, ch * 3)
    })

    // Draw current iris dot
    const dotX = irisX * w
    const dotY = irisY * h
    ctx.beginPath()
    ctx.arc(dotX, dotY, 8, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(34,211,238,0.9)'
    ctx.fill()
    ctx.beginPath()
    ctx.arc(dotX, dotY, 12, 0, Math.PI * 2)
    ctx.strokeStyle = 'rgba(34,211,238,0.3)'
    ctx.lineWidth = 2
    ctx.stroke()

  }, [irisX, irisY, gridX, gridY])

  const dir = gazeDirection || 'center'
  const dirColors = {
    center: '#34d399',
    left:   '#22d3ee',
    right:  '#22d3ee',
    up:     '#818cf8',
    down:   '#fbbf24',
    away:   '#fb7185',
  }

  return (
    <div className="space-y-3">
      {/* Canvas heatmap */}
      <div className="relative rounded-xl overflow-hidden border border-white/8 bg-navy-800/50">
        {/* Screen outline (simulated) */}
        <div className="absolute inset-3 border border-cyan-500/20 rounded-lg pointer-events-none" />
        <canvas
          ref={canvasRef}
          width={280}
          height={200}
          className="w-full block"
          style={{ imageRendering: 'pixelated' }}
        />
        <div className="absolute top-2 left-2 text-[9px] text-slate-500 font-mono">GAZE HEATMAP</div>
      </div>

      {/* Direction indicator */}
      <div className="grid grid-cols-3 gap-1 p-3 glass-card rounded-xl">
        {['↖', '↑', '↗', '←', '●', '→', '↙', '↓', '↘'].map((arrow, i) => {
          const mapping = ['','up','','left','center','right','','down','']
          const d = mapping[i]
          const isActive = d === dir
          return (
            <div
              key={i}
              className={`text-center text-sm py-1 rounded-lg transition-all duration-200 ${
                isActive ? 'text-white font-bold scale-125' : 'text-slate-600'
              }`}
              style={isActive ? { color: dirColors[dir], textShadow: `0 0 8px ${dirColors[dir]}` } : {}}
            >
              {arrow}
            </div>
          )
        })}
      </div>

      {/* Direction label */}
      <div className="text-center">
        <span className="text-xs text-slate-500">Looking: </span>
        <span className="text-sm font-semibold capitalize" style={{ color: dirColors[dir] }}>
          {dir}
        </span>
      </div>
    </div>
  )
}
