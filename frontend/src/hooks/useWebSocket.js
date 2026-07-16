import { useEffect, useRef, useState, useCallback } from 'react'
import { io } from 'socket.io-client'
import toast from 'react-hot-toast'

const BACKEND_URL = 'http://localhost:5000'

export function useWebSocket() {
  const socketRef = useRef(null)
  const [connected, setConnected] = useState(false)
  const [liveData, setLiveData] = useState(null)
  const [lastAlert, setLastAlert] = useState(null)

  useEffect(() => {
    const socket = io(BACKEND_URL, {
      transports: ['websocket', 'polling'],
      reconnectionAttempts: 10,
      reconnectionDelay: 1000,
    })
    socketRef.current = socket

    socket.on('connect', () => {
      setConnected(true)
      console.log('[WS] Connected to VisionFocus backend')
    })

    socket.on('disconnect', () => {
      setConnected(false)
      console.log('[WS] Disconnected')
    })

    socket.on('gaze_update', (data) => {
      setLiveData(data)
      if (data.alert) {
        setLastAlert(data.alert)
        // Show toast for HIGH and MEDIUM alerts
        if (data.alert.level === 'HIGH') {
          toast.error(data.alert.message, { duration: 4000, id: data.alert.code })
        } else if (data.alert.level === 'MEDIUM') {
          toast(data.alert.message, {
            icon: '⚠️',
            duration: 3000,
            id: data.alert.code,
            style: { borderColor: 'rgba(251,191,36,0.5)' },
          })
        }
      }
    })

    return () => socket.disconnect()
  }, [])

  const startSession = useCallback(async () => {
    const res = await fetch(`${BACKEND_URL}/api/session/start`, { method: 'POST' })
    return res.json()
  }, [])

  const stopSession = useCallback(async () => {
    const res = await fetch(`${BACKEND_URL}/api/session/stop`, { method: 'POST' })
    return res.json()
  }, [])

  const fetchSessions = useCallback(async () => {
    const res = await fetch(`${BACKEND_URL}/api/sessions`)
    return res.json()
  }, [])

  const fetchSession = useCallback(async (id) => {
    const res = await fetch(`${BACKEND_URL}/api/sessions/${id}`)
    return res.json()
  }, [])

  return { connected, liveData, lastAlert, startSession, stopSession, fetchSessions, fetchSession }
}
