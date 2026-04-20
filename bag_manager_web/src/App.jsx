import React, { useEffect, useState } from 'react'
import { bagApi } from './api'
import { useBagList, useStatus } from './hooks/useApi'
import {
  RecordingPanel,
  PlaybackPanel,
  TrimPanel,
  BagListPanel,
} from './components/Panels'
import { AlertCircle, CheckCircle, Loader, Radio } from 'lucide-react'

export default function App() {
  const { bags, loading: bagsLoading, error: bagsError, refetch } = useBagList()
  const { status, error: statusError } = useStatus()
  const [apiConnected, setApiConnected] = useState(false)
  const [message, setMessage] = useState(null)

  // ── 守護 WebSocket：視窗關閉時自動停止錄製 ──────────────
  useEffect(() => {
    const wsUrl = `ws://${window.location.hostname}:8000/ws/guardian`
    let ws
    let heartbeatInterval

    const connect = () => {
      ws = new WebSocket(wsUrl)
      ws.onopen = () => {
        // 每 10 秒送出心跳 ping
        heartbeatInterval = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) ws.send('ping')
        }, 10000)
      }
      ws.onclose = () => clearInterval(heartbeatInterval)
      ws.onerror = () => clearInterval(heartbeatInterval)
    }

    connect()

    return () => {
      clearInterval(heartbeatInterval)
      if (ws) ws.close()
    }
  }, [])

  useEffect(() => {
    const checkConnection = async () => {
      try {
        await bagApi.healthCheck()
        setApiConnected(true)
      } catch {
        setApiConnected(false)
      }
    }
    checkConnection()
    const interval = setInterval(checkConnection, 5000)
    return () => clearInterval(interval)
  }, [])

  const showMessage = (text, type = 'info') => {
    setMessage({ text, type })
    setTimeout(() => setMessage(null), 3000)
  }

  const handleStartRecording = async (bagName, topics) => {
    try {
      await bagApi.startRecording(bagName, topics)
      showMessage('錄製已開始', 'success')
    } catch (err) {
      showMessage(`錯誤: ${err.message}`, 'error')
    }
  }

  const handleStopRecording = async () => {
    try {
      await bagApi.stopRecording()
      showMessage('錄製已停止', 'success')
      await refetch()
    } catch (err) {
      showMessage(`錯誤: ${err.message}`, 'error')
    }
  }

  const handleStartPlayback = async (bagName) => {
    try {
      await bagApi.startPlayback(bagName)
      showMessage('播放已開始', 'success')
    } catch (err) {
      showMessage(`錯誤: ${err.message}`, 'error')
    }
  }

  const handleStopPlayback = async () => {
    try {
      await bagApi.stopPlayback()
      showMessage('播放已停止', 'success')
    } catch (err) {
      showMessage(`錯誤: ${err.message}`, 'error')
    }
  }

  const handleTrim = async (bagName, startTime, endTime, outputName) => {
    try {
      await bagApi.trimBag(bagName, startTime, endTime, outputName)
      showMessage('剪輯完成', 'success')
      await refetch()
    } catch (err) {
      showMessage(`錯誤: ${err.message}`, 'error')
    }
  }

  const handleDeleteBag = async (bagName) => {
    try {
      await bagApi.deleteBag(bagName)
      showMessage(`已刪除: ${bagName}`, 'success')
      await refetch()
    } catch (err) {
      showMessage(`錯誤: ${err.message}`, 'error')
    }
  }

  return (
    <div className="min-h-screen" style={{ background: '#0f1117' }}>
      {/* Top bar */}
      <header style={{ background: '#151822', borderBottom: '1px solid #2a2f45' }}
        className="px-6 py-3 flex items-center justify-between sticky top-0 z-10">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <Radio className="w-5 h-5" style={{ color: '#6366f1' }} />
            <span className="font-bold text-lg tracking-tight" style={{ color: '#e2e8f0' }}>
              Bag Manager
            </span>
          </div>
          <span style={{ color: '#3a4060', fontSize: '18px' }}>|</span>
          <span className="text-sm" style={{ color: '#6b7280' }}>ROS2 Humble</span>
        </div>

        <div className="flex items-center gap-3">
          {/* Live status badges */}
          {status?.recording && (
            <span className="flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full"
              style={{ background: 'rgba(239,68,68,0.15)', color: '#f87171' }}>
              <span className="w-1.5 h-1.5 rounded-full bg-red-400 animate-pulse inline-block" />
              REC
            </span>
          )}
          {status?.playing && (
            <span className="flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full"
              style={{ background: 'rgba(34,197,94,0.15)', color: '#4ade80' }}>
              <span className="w-1.5 h-1.5 rounded-full bg-green-400 inline-block" />
              PLAY
            </span>
          )}
          {/* API status dot */}
          <div className="flex items-center gap-1.5 text-xs" style={{ color: apiConnected ? '#4ade80' : '#f87171' }}>
            <span className={`w-2 h-2 rounded-full ${apiConnected ? 'bg-green-400' : 'bg-red-400'}`} />
            {apiConnected ? 'Connected' : 'Disconnected'}
          </div>
        </div>
      </header>

      {/* Toast message */}
      {message && (
        <div className="fixed top-16 right-4 z-50 flex items-center gap-2 px-4 py-3 rounded-lg shadow-lg text-sm font-medium"
          style={{
            background: message.type === 'success' ? 'rgba(34,197,94,0.15)'
              : message.type === 'error' ? 'rgba(239,68,68,0.15)'
              : 'rgba(99,102,241,0.15)',
            border: `1px solid ${message.type === 'success' ? 'rgba(74,222,128,0.4)'
              : message.type === 'error' ? 'rgba(248,113,113,0.4)'
              : 'rgba(165,180,252,0.4)'}`,
            color: message.type === 'success' ? '#4ade80'
              : message.type === 'error' ? '#f87171'
              : '#a5b4fc',
          }}>
          {message.type === 'success' && <CheckCircle className="w-4 h-4" />}
          {message.type === 'error' && <AlertCircle className="w-4 h-4" />}
          {message.type === 'info' && <Loader className="w-4 h-4 animate-spin" />}
          {message.text}
        </div>
      )}

      {/* Main layout */}
      <main className="px-6 py-6 max-w-screen-xl mx-auto">
        {/* Top row: Record + Playback */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-4">
          <RecordingPanel
            onStart={handleStartRecording}
            onStop={handleStopRecording}
            isRecording={status?.recording || false}
          />
          <PlaybackPanel
            bags={bags}
            onPlay={handleStartPlayback}
            onStop={handleStopPlayback}
            isPlaying={status?.playing || false}
            currentPlayback={status?.current_playback}
          />
        </div>

        {/* Trim row */}
        <div className="mb-4">
          <TrimPanel bags={bags} onTrim={handleTrim} />
        </div>

        {/* Bag list */}
        <BagListPanel
          bags={bags}
          onDelete={handleDeleteBag}
          loading={bagsLoading}
        />
      </main>
    </div>
  )
}
