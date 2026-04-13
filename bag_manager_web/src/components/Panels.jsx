import React, { useEffect } from 'react'
import { StopCircle, Square, Play, Trash2, Scissors, RefreshCw, Circle } from 'lucide-react'
import { bagApi } from '../api'

// ── 顏色 tokens ─────────────────────────────────────────────
const C = {
  bg:       '#151822',
  bgDeep:   '#0f1117',
  border:   '#2a2f45',
  borderHi: '#3a4060',
  text:     '#e2e8f0',
  textMid:  '#94a3b8',
  textDim:  '#4b5563',
  indigo:   '#6366f1',
  indigoHi: '#818cf8',
  green:    '#4ade80',
  greenDim: 'rgba(74,222,128,0.15)',
  red:      '#f87171',
  redDim:   'rgba(239,68,68,0.15)',
  yellow:   '#fbbf24',
  yellowDim:'rgba(251,191,36,0.15)',
}

// ── Card wrapper ─────────────────────────────────────────────
function Card({ children, style }) {
  return (
    <div style={{
      background: C.bg,
      border: `1px solid ${C.border}`,
      borderRadius: '12px',
      padding: '20px',
      ...style,
    }}>
      {children}
    </div>
  )
}

// ── Section title ────────────────────────────────────────────
function SectionTitle({ icon: Icon, iconColor, children, badge }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
      <Icon style={{ width: 18, height: 18, color: iconColor || C.indigoHi, flexShrink: 0 }} />
      <span style={{ fontWeight: 700, fontSize: '15px', color: C.text, flex: 1 }}>{children}</span>
      {badge}
    </div>
  )
}

// ── Label ────────────────────────────────────────────────────
function Label({ children }) {
  return <div style={{ fontSize: '12px', color: C.textMid, marginBottom: '6px', fontWeight: 500 }}>{children}</div>
}

// ── Input / Select base style ────────────────────────────────
const inputStyle = {
  width: '100%',
  background: C.bgDeep,
  border: `1px solid ${C.border}`,
  borderRadius: '8px',
  padding: '8px 12px',
  color: C.text,
  fontSize: '13px',
  outline: 'none',
}

// ── Button ───────────────────────────────────────────────────
function Btn({ children, onClick, disabled, color = 'indigo', outline, style }) {
  const colors = {
    indigo: { bg: 'rgba(99,102,241,0.85)', hover: '#6366f1', text: '#fff' },
    red:    { bg: 'rgba(239,68,68,0.85)',  hover: '#ef4444', text: '#fff' },
    green:  { bg: 'rgba(34,197,94,0.85)',  hover: '#22c55e', text: '#fff' },
    yellow: { bg: 'rgba(245,158,11,0.85)', hover: '#f59e0b', text: '#fff' },
    ghost:  { bg: 'transparent',           hover: C.border,  text: C.textMid, border: C.border },
  }
  const c = colors[color] || colors.indigo
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '6px',
        padding: '8px 16px',
        borderRadius: '8px',
        fontSize: '13px',
        fontWeight: 600,
        cursor: disabled ? 'not-allowed' : 'pointer',
        opacity: disabled ? 0.4 : 1,
        background: outline ? 'transparent' : c.bg,
        border: `1px solid ${outline ? c.bg : 'transparent'}`,
        color: outline ? c.bg : c.text,
        transition: 'opacity 0.15s',
        ...style,
      }}
    >{children}</button>
  )
}

// ── 格式化時間：智慧省略小時位 ──────────────────────────────
function formatDuration(sec) {
  if (!sec || sec <= 0) return '00:00'
  const totalMs = Math.round(sec * 1000)
  const ms = totalMs % 1000
  const totalSec = Math.floor(totalMs / 1000)
  const h = Math.floor(totalSec / 3600)
  const m = Math.floor((totalSec % 3600) / 60)
  const s = totalSec % 60
  const mm = String(m).padStart(2, '0')
  const ss = String(s).padStart(2, '0')
  const msStr = ms > 0 ? `.${String(ms).padStart(3, '0')}` : ''
  if (h > 0) return `${h}:${mm}:${ss}${msStr}`
  return `${mm}:${ss}${msStr}`
}

// ── 錄製面板 ─────────────────────────────────────────────────
export function RecordingPanel({ onStart, onStop, isRecording }) {
  const [bagName, setBagName] = React.useState('')
  const [availableTopics, setAvailableTopics] = React.useState([])
  const [selectedTopics, setSelectedTopics] = React.useState([])
  const [loadingTopics, setLoadingTopics] = React.useState(false)

  const fetchTopics = async () => {
    setLoadingTopics(true)
    try {
      const res = await bagApi.listTopics()
      const topics = res.data.topics || []
      setAvailableTopics(topics)
      setSelectedTopics(topics)
    } catch {
      setAvailableTopics([])
    } finally {
      setLoadingTopics(false)
    }
  }

  useEffect(() => { fetchTopics() }, [])

  const toggleTopic = (topic) =>
    setSelectedTopics(prev => prev.includes(topic) ? prev.filter(t => t !== topic) : [...prev, topic])

  const handleStart = () => { onStart(bagName || undefined, selectedTopics); setBagName('') }

  return (
    <Card>
      <SectionTitle
        icon={Circle}
        iconColor={isRecording ? C.red : C.textDim}
        badge={isRecording && (
          <span style={{
            display: 'inline-flex', alignItems: 'center', gap: '5px',
            fontSize: '11px', fontWeight: 600, color: C.red,
            background: C.redDim, padding: '2px 8px', borderRadius: '99px',
          }}>
            <span style={{ width: 6, height: 6, borderRadius: '50%', background: C.red, animation: 'pulse 1s infinite' }} />
            REC
          </span>
        )}
      >
        錄製
      </SectionTitle>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        {/* 名稱 */}
        <div>
          <Label>Bag 名稱（選填）</Label>
          <input
            style={inputStyle}
            value={bagName}
            onChange={e => setBagName(e.target.value)}
            placeholder="留空自動產生時間戳記"
            disabled={isRecording}
          />
        </div>

        {/* Topics */}
        <div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px' }}>
            <Label>Topics</Label>
            <div style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
              <button onClick={() => setSelectedTopics(availableTopics)} disabled={isRecording}
                style={{ fontSize: '11px', color: C.indigoHi, cursor: 'pointer', background: 'none', border: 'none' }}>全選</button>
              <span style={{ color: C.borderHi, fontSize: '11px' }}>·</span>
              <button onClick={() => setSelectedTopics([])} disabled={isRecording}
                style={{ fontSize: '11px', color: C.indigoHi, cursor: 'pointer', background: 'none', border: 'none' }}>清除</button>
              <span style={{ color: C.borderHi, fontSize: '11px' }}>·</span>
              <button onClick={fetchTopics} disabled={isRecording || loadingTopics}
                style={{ fontSize: '11px', color: C.indigoHi, cursor: 'pointer', background: 'none', border: 'none', display: 'flex', alignItems: 'center', gap: '3px' }}>
                <RefreshCw style={{ width: 11, height: 11 }} />刷新
              </button>
            </div>
          </div>

          {loadingTopics ? (
            <div style={{ textAlign: 'center', padding: '16px', color: C.textMid, fontSize: '12px' }}>載入中...</div>
          ) : availableTopics.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '16px', color: C.textDim, fontSize: '12px',
              border: `1px dashed ${C.border}`, borderRadius: '8px' }}>
              無可用 Topics（需有 ROS2 節點運行）
            </div>
          ) : (
            <div style={{ maxHeight: '160px', overflowY: 'auto', border: `1px solid ${C.border}`,
              borderRadius: '8px', padding: '6px' }}>
              {availableTopics.map(topic => (
                <label key={topic} style={{ display: 'flex', alignItems: 'center', gap: '8px',
                  padding: '5px 8px', borderRadius: '6px', cursor: 'pointer',
                  background: selectedTopics.includes(topic) ? 'rgba(99,102,241,0.08)' : 'transparent' }}>
                  <input type="checkbox" checked={selectedTopics.includes(topic)}
                    onChange={() => toggleTopic(topic)} disabled={isRecording} />
                  <span style={{ fontSize: '12px', fontFamily: 'monospace', color: C.text }}>{topic}</span>
                </label>
              ))}
            </div>
          )}
          <div style={{ fontSize: '11px', color: C.textDim, marginTop: '4px' }}>
            已選 {selectedTopics.length} / {availableTopics.length}
          </div>
        </div>

        {/* Buttons */}
        <div style={{ display: 'flex', gap: '8px' }}>
          <Btn onClick={handleStart} disabled={isRecording || selectedTopics.length === 0} color="red" style={{ flex: 1 }}>
            <StopCircle style={{ width: 15, height: 15 }} />
            開始錄製
          </Btn>
          <Btn onClick={onStop} disabled={!isRecording} color="ghost" style={{ flex: 1 }}>
            <Square style={{ width: 15, height: 15 }} />
            停止
          </Btn>
        </div>
      </div>
    </Card>
  )
}

// ── 播放面板 ─────────────────────────────────────────────────
export function PlaybackPanel({ bags, onPlay, onStop, isPlaying, currentPlayback }) {
  const [selectedBag, setSelectedBag] = React.useState('')
  const [elapsed, setElapsed] = React.useState(0)

  const playingBag = bags.find(b => b.name === currentPlayback)
  const duration = playingBag?.duration || 0

  useEffect(() => {
    if (!isPlaying) { setElapsed(0); return }
    setElapsed(0)
    const timer = setInterval(() => {
      setElapsed(prev => {
        if (duration > 0 && prev >= duration) { clearInterval(timer); return duration }
        return prev + 0.5
      })
    }, 500)
    return () => clearInterval(timer)
  }, [isPlaying, currentPlayback, duration])

  const selectedBagObj = bags.find(b => b.name === selectedBag)
  const progressPct = duration > 0 ? Math.min((elapsed / duration) * 100, 100) : 0

  return (
    <Card>
      <SectionTitle icon={Play} iconColor={isPlaying ? C.green : C.textDim}>
        播放
      </SectionTitle>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        <div>
          <Label>選擇 Bag</Label>
          <select
            value={selectedBag}
            onChange={e => setSelectedBag(e.target.value)}
            disabled={isPlaying}
            style={{ ...inputStyle, appearance: 'none' }}
          >
            <option value="">── 選擇一個 Bag ──</option>
            {bags.map(bag => (
              <option key={bag.name} value={bag.name}>
                {bag.name}  ·  {bag.size_mb} MB  ·  {formatDuration(bag.duration)}
              </option>
            ))}
          </select>
        </div>

        {/* Topics preview */}
        {selectedBag && !isPlaying && selectedBagObj?.topics?.length > 0 && (
          <div style={{ background: C.bgDeep, border: `1px solid ${C.border}`, borderRadius: '8px', padding: '10px' }}>
            <div style={{ fontSize: '11px', color: C.textMid, marginBottom: '6px', fontWeight: 600 }}>TOPICS</div>
            <div style={{ maxHeight: '80px', overflowY: 'auto' }}>
              {selectedBagObj.topics.map(t => (
                <div key={t} style={{ fontSize: '11px', fontFamily: 'monospace', color: C.textMid, padding: '1px 0' }}>{t}</div>
              ))}
            </div>
          </div>
        )}

        {/* Progress */}
        {isPlaying && currentPlayback && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', color: C.textMid, marginBottom: '6px' }}>
              <span style={{ fontFamily: 'monospace', color: C.text, fontSize: '11px' }}>{currentPlayback}</span>
              <span style={{ fontVariantNumeric: 'tabular-nums', color: C.green }}>
                {formatDuration(elapsed)} <span style={{ color: C.textDim }}>/</span> {formatDuration(duration)}
              </span>
            </div>
            <div style={{ height: '4px', background: C.border, borderRadius: '99px', overflow: 'hidden' }}>
              <div style={{ height: '100%', width: `${progressPct}%`, background: C.green,
                borderRadius: '99px', transition: 'width 0.5s linear' }} />
            </div>
          </div>
        )}

        <div style={{ display: 'flex', gap: '8px' }}>
          <Btn onClick={() => selectedBag && onPlay(selectedBag)} disabled={!selectedBag || isPlaying} color="green" style={{ flex: 1 }}>
            <Play style={{ width: 15, height: 15 }} />
            播放
          </Btn>
          <Btn onClick={onStop} disabled={!isPlaying} color="ghost" style={{ flex: 1 }}>
            <Square style={{ width: 15, height: 15 }} />
            停止
          </Btn>
        </div>
      </div>
    </Card>
  )
}

// ── 剪輯面板 ─────────────────────────────────────────────────
export function TrimPanel({ bags, onTrim }) {
  const [selectedBag, setSelectedBag] = React.useState('')
  const [startTime, setStartTime] = React.useState(0)
  const [endTime, setEndTime] = React.useState(10)
  const [outputName, setOutputName] = React.useState('')
  const [loading, setLoading] = React.useState(false)

  const currentBag = bags.find(b => b.name === selectedBag)
  const maxDuration = currentBag?.duration || 0

  useEffect(() => {
    if (maxDuration > 0) { setStartTime(0); setEndTime(maxDuration) }
  }, [selectedBag, maxDuration])

  const handleTrim = async () => {
    if (!selectedBag || endTime <= startTime) { alert('請選擇有效的 Bag 和時間範圍'); return }
    setLoading(true)
    try {
      await onTrim(selectedBag, startTime, endTime, outputName || undefined)
      setSelectedBag(''); setOutputName('')
    } catch (err) { alert(`錯誤: ${err.message}`) }
    finally { setLoading(false) }
  }

  const leftPct  = maxDuration > 0 ? (startTime / maxDuration) * 100 : 0
  const widthPct = maxDuration > 0 ? ((endTime - startTime) / maxDuration) * 100 : 0

  return (
    <Card>
      <SectionTitle icon={Scissors} iconColor={C.yellow}>
        剪輯
      </SectionTitle>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '14px' }}>
        {/* 來源 Bag */}
        <div style={{ gridColumn: '1 / -1' }}>
          <Label>來源 Bag</Label>
          <select value={selectedBag} onChange={e => setSelectedBag(e.target.value)}
            style={{ ...inputStyle, appearance: 'none' }}>
            <option value="">── 選擇一個 Bag ──</option>
            {bags.map(bag => (
              <option key={bag.name} value={bag.name}>
                {bag.name}  ·  {formatDuration(bag.duration)}
              </option>
            ))}
          </select>
        </div>

        {/* 時間軸 */}
        {maxDuration > 0 && (
          <div style={{ gridColumn: '1 / -1' }}>
            <div style={{ position: 'relative', height: '8px', background: C.border, borderRadius: '99px', overflow: 'hidden', marginBottom: '6px' }}>
              <div style={{ position: 'absolute', height: '100%', left: `${leftPct}%`,
                width: `${widthPct}%`, background: C.yellow, borderRadius: '99px' }} />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '11px', color: C.textDim }}>
              <span>0:00</span>
              <span style={{ color: C.yellow, fontWeight: 600 }}>
                剪輯 {formatDuration(endTime - startTime)}
              </span>
              <span>{formatDuration(maxDuration)}</span>
            </div>
          </div>
        )}

        {/* 開始 / 結束 */}
        <div>
          <Label>開始（秒）</Label>
          <input type="number" value={startTime} onChange={e => setStartTime(parseFloat(e.target.value))}
            min="0" max={maxDuration || undefined} step="0.1" style={inputStyle} />
        </div>
        <div>
          <Label>結束（秒）</Label>
          <input type="number" value={endTime} onChange={e => setEndTime(parseFloat(e.target.value))}
            min={startTime} max={maxDuration || undefined} step="0.1" style={inputStyle} />
        </div>

        {/* 輸出名稱 */}
        <div style={{ gridColumn: '1 / -1' }}>
          <Label>輸出名稱（選填）</Label>
          <input type="text" value={outputName} onChange={e => setOutputName(e.target.value)}
            placeholder="留空自動產生" style={inputStyle} />
        </div>

        {/* 按鈕 */}
        <div style={{ gridColumn: '1 / -1' }}>
          <Btn onClick={handleTrim} disabled={!selectedBag || loading} color="yellow" style={{ width: '100%' }}>
            <Scissors style={{ width: 15, height: 15 }} />
            {loading ? '剪輯中...' : '開始剪輯'}
          </Btn>
        </div>
      </div>
    </Card>
  )
}

// ── Bag 列表 ──────────────────────────────────────────────────
export function BagListPanel({ bags, onDelete, loading }) {
  return (
    <Card>
      <SectionTitle icon={Play} iconColor={C.indigoHi}>
        Bag 列表
        <span style={{ fontSize: '12px', color: C.textDim, fontWeight: 400, marginLeft: '6px' }}>
          ({bags.length})
        </span>
      </SectionTitle>

      {loading ? (
        <div style={{ textAlign: 'center', padding: '32px', color: C.textDim, fontSize: '13px' }}>載入中...</div>
      ) : bags.length === 0 ? (
        <div style={{ textAlign: 'center', padding: '32px', color: C.textDim, fontSize: '13px',
          border: `1px dashed ${C.border}`, borderRadius: '8px' }}>
          尚無任何 Bag 檔案
        </div>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
            <thead>
              <tr style={{ borderBottom: `1px solid ${C.border}` }}>
                {['名稱', '大小', '時長', '建立時間', ''].map((h, i) => (
                  <th key={i} style={{ padding: '8px 12px', textAlign: i >= 1 ? 'right' : 'left',
                    color: C.textDim, fontWeight: 600, fontSize: '11px', whiteSpace: 'nowrap' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {bags.map(bag => (
                <tr key={bag.name} style={{ borderBottom: `1px solid ${C.border}` }}>
                  <td style={{ padding: '10px 12px', fontFamily: 'monospace', fontSize: '12px', color: C.text }}>{bag.name}</td>
                  <td style={{ padding: '10px 12px', textAlign: 'right', color: C.textMid, whiteSpace: 'nowrap' }}>{bag.size_mb} MB</td>
                  <td style={{ padding: '10px 12px', textAlign: 'right', color: C.indigoHi, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap' }}>
                    {bag.duration > 0 ? formatDuration(bag.duration) : '—'}
                  </td>
                  <td style={{ padding: '10px 12px', textAlign: 'right', color: C.textDim, fontSize: '12px', whiteSpace: 'nowrap' }}>
                    {new Date(bag.created_str).toLocaleString('zh-TW', { hour12: false })}
                  </td>
                  <td style={{ padding: '10px 12px', textAlign: 'right' }}>
                    <button
                      onClick={() => { if (confirm(`確定要刪除 ${bag.name}？`)) onDelete(bag.name) }}
                      style={{ background: 'none', border: 'none', cursor: 'pointer', color: C.textDim,
                        padding: '4px', borderRadius: '6px' }}
                      onMouseEnter={e => e.currentTarget.style.color = C.red}
                      onMouseLeave={e => e.currentTarget.style.color = C.textDim}
                    >
                      <Trash2 style={{ width: 15, height: 15 }} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}


