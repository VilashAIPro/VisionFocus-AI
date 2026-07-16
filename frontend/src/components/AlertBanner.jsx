import { motion, AnimatePresence } from 'framer-motion'
import { AlertTriangle, Info, AlertCircle, ShieldAlert, X } from 'lucide-react'
import { useState, useEffect } from 'react'

const ICONS = {
  HIGH:   <ShieldAlert size={16} className="text-rose-400 shrink-0" />,
  MEDIUM: <AlertTriangle size={16} className="text-amber-400 shrink-0" />,
  LOW:    <AlertCircle size={16} className="text-cyan-400 shrink-0" />,
  INFO:   <Info size={16} className="text-indigo-400 shrink-0" />,
}

const CLASSES = {
  HIGH:   'alert-high   border',
  MEDIUM: 'alert-medium border',
  LOW:    'alert-low    border',
  INFO:   'alert-info   border',
}

export default function AlertBanner({ alerts = [] }) {
  const [dismissed, setDismissed] = useState(new Set())

  const visible = alerts.filter((a, i) => !dismissed.has(i)).slice(-5).reverse()

  return (
    <div className="space-y-2">
      <AnimatePresence>
        {visible.length === 0 && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="text-center py-6 text-slate-500 text-sm"
          >
            <ShieldAlert size={28} className="mx-auto mb-2 text-slate-600" />
            No alerts — session clean ✅
          </motion.div>
        )}
        {visible.map((alert, idx) => (
          <motion.div
            key={`${alert.code}-${alert.timestamp}`}
            initial={{ opacity: 0, x: 40 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 40 }}
            transition={{ duration: 0.25 }}
            className={`flex items-start gap-3 p-3 rounded-xl ${CLASSES[alert.level] || CLASSES.INFO}`}
          >
            {ICONS[alert.level] || ICONS.INFO}
            <div className="flex-1 min-w-0">
              <p className="text-xs font-semibold text-slate-200 leading-tight">{alert.message}</p>
              <p className="text-[10px] text-slate-500 mt-0.5">
                {new Date(alert.timestamp * 1000).toLocaleTimeString()} · {alert.level}
              </p>
            </div>
            <button
              onClick={() => setDismissed(d => new Set([...d, alerts.indexOf(alert)]))}
              className="text-slate-500 hover:text-slate-300 transition-colors"
            >
              <X size={12} />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
