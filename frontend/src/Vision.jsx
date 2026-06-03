import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import AnalysisConfig from './components/vision/AnalysisConfig.jsx'
import ProgressBox from './components/vision/ProgressBox.jsx'
import ResultPanel from './components/vision/ResultPanel.jsx'
import UploadHistoryPanel from './components/vision/UploadHistoryPanel.jsx'
import { API_URL } from './config/api.js'

function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) {
    return '0 B'
  }

  const units = ['B', 'KB', 'MB', 'GB']
  let value = bytes
  let unitIndex = 0

  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024
    unitIndex += 1
  }

  const decimals = value >= 100 || unitIndex === 0 ? 0 : 1
  return `${value.toFixed(decimals)} ${units[unitIndex]}`
}

function estimateUploadTimeoutMs(fileSizeBytes) {
  if (!Number.isFinite(fileSizeBytes) || fileSizeBytes <= 0) {
    return 3 * 60 * 1000
  }

  const fileSizeMb = fileSizeBytes / (1024 * 1024)
  const baseTimeoutMs = 3 * 60 * 1000
  const timeoutPerMbMs = 6 * 1000
  const maxTimeoutMs = 60 * 60 * 1000

  return Math.min(maxTimeoutMs, Math.max(baseTimeoutMs, baseTimeoutMs + Math.ceil(fileSizeMb * timeoutPerMbMs)))
}

function normalizeAnalysisResult(payload) {
  if (!payload || typeof payload !== 'object') {
    return null
  }

  const shotsTaken = Number(payload.shots_taken) || 0
  const shotsMade = Number(payload.shots_made) || 0
  const framesProcessed = Number(payload.frames_processed) || 0
  const formAnalysis = payload.form_analysis || (
    payload.form_label || payload.form_summary || payload.form_score !== undefined
      ? {
          label: String(payload.form_label || 'NO POSE'),
          score: Number(payload.form_score) || 0,
          summary: String(payload.form_summary || ''),
        }
      : {}
  )

  return {
    ...payload,
    shots_taken: shotsTaken,
    shots_made: shotsMade,
    frames_processed: framesProcessed,
    form_analysis: formAnalysis,
  }
}

function compactResponsePreview(text) {
  if (!text || typeof text !== 'string') {
    return ''
  }

  const plain = text
    .replace(/<[^>]*>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()

  if (!plain) {
    return ''
  }

  return plain.length > 180
    ? `${plain.slice(0, 180)}...`
    : plain
}

function buildServerErrorMessage(xhr, data, rawText) {
  const status = Number(xhr?.status || 0)
  const statusText = xhr?.statusText ? ` ${xhr.statusText}` : ''
  const contentType = xhr?.getResponseHeader ? (xhr.getResponseHeader('content-type') || '') : ''

  const backendError = data?.error || data?.message
  if (backendError) {
    return String(backendError)
  }

  if (status === 413) {
    return 'Ukuran upload terlalu besar untuk server. Coba kompres video atau kurangi durasi.'
  }

  if (status === 502 || status === 503 || status === 504) {
    return `Gateway timeout/upstream error (${status}). Proses backend kemungkinan terlalu lama atau sedang restart.`
  }

  if (status === 0) {
    return 'Tidak ada respons dari server. Periksa koneksi atau status backend.'
  }

  const preview = compactResponsePreview(rawText)
  const previewText = preview ? ` Detail: ${preview}` : ''
  const typeText = contentType ? ` [${contentType}]` : ''
  return `Respons server ${status}${statusText}${typeText} tidak valid.${previewText}`
}

function Vision() {
  const navigate = useNavigate()
  const xhrRef = useRef(null)
  const progressPollTimerRef = useRef(null)
  const seenBackendStepsRef = useRef(new Set())
  const fileInputRef = useRef(null)
  const [file, setFile] = useState(null)
  const [dragActive, setDragActive] = useState(false)
  const [isProcessing, setIsProcessing] = useState(false)
  const [progressValue, setProgressValue] = useState(0)
  const [progressLogs, setProgressLogs] = useState([])
  const [result, setResult] = useState(null)
  const [models, setModels] = useState([])
  const [selectedModel, setSelectedModel] = useState('')
  const [modelsLoading, setModelsLoading] = useState(true)
  const [modelsError, setModelsError] = useState(null)
  const [historyItems, setHistoryItems] = useState([])
  const [historyLoading, setHistoryLoading] = useState(true)
  const [activeAnalysisId, setActiveAnalysisId] = useState('')
  const [previewVideoUrl, setPreviewVideoUrl] = useState('')
  const [videoError, setVideoError] = useState(null)
  const [error, setError] = useState(null)

  const stopProgressPolling = useCallback(() => {
    if (progressPollTimerRef.current) {
      window.clearInterval(progressPollTimerRef.current)
      progressPollTimerRef.current = null
    }
  }, [])

  const loadUploadHistory = useCallback(async (silent = false) => {
    if (!silent) {
      setHistoryLoading(true)
    }

    try {
      const response = await fetch(`${API_URL}/api/upload-history?limit=150`)
      if (!response.ok) {
        throw new Error(`Gagal memuat history upload (${response.status})`)
      }

      const payload = await response.json()
      setHistoryItems(Array.isArray(payload?.items) ? payload.items : [])
    } catch {
      if (!silent) {
        setHistoryItems([])
      }
    } finally {
      if (!silent) {
        setHistoryLoading(false)
      }
    }
  }, [])

  const startProgressPolling = useCallback((requestId) => {
    stopProgressPolling()
    if (!requestId) {
      return
    }

    const poll = async () => {
      try {
        const response = await fetch(`${API_URL}/api/analyze-progress/${encodeURIComponent(requestId)}`)
        if (!response.ok) {
          return
        }
        const payload = await response.json()

        if (Number.isFinite(payload?.progress)) {
          setProgressValue((prev) => Math.max(prev, Math.min(99, Number(payload.progress))))
        }

        if (Array.isArray(payload?.steps)) {
          setProgressLogs((prev) => {
            const logs = [...prev]
            const seen = seenBackendStepsRef.current

            payload.steps.forEach((step) => {
              const stepKey = `${step?.id ?? ''}-${step?.ts ?? ''}-${step?.stage ?? ''}-${step?.detail ?? ''}`
              if (seen.has(stepKey)) {
                return
              }
              seen.add(stepKey)

              const stage = step?.stage ? String(step.stage) : 'processing'
              const pct = Number.isFinite(step?.progress) ? ` (${step.progress}%)` : ''
              const detail = step?.detail ? ` - ${step.detail}` : ''
              logs.push(`[BE] ${stage}${pct}${detail}`)
            })

            return logs.slice(-180)
          })
        }

        if (payload?.status === 'done' && payload?.output_video) {
          stopProgressPolling()
          xhrRef.current = null
          setProgressValue(100)
          setProgressLogs((prev) => [...prev, '[FE] Backend selesai. Menampilkan hasil akhir.'])
          setResult(normalizeAnalysisResult(payload))
          setActiveAnalysisId(String(payload.analysis_request_id || ''))
          setIsProcessing(false)
          loadUploadHistory(true)
          return
        }

        if (payload?.status === 'failed') {
          stopProgressPolling()
          xhrRef.current = null
          setError(payload?.detail || payload?.error_message || 'Analisis gagal di backend.')
          setProgressLogs((prev) => [...prev, `[FE] Gagal: ${payload?.detail || 'Analisis gagal di backend.'}`])
          setIsProcessing(false)
        }
      } catch {
        // Ignore transient polling errors and keep current progress state.
      }
    }

    poll()
    progressPollTimerRef.current = window.setInterval(poll, 1200)
  }, [stopProgressPolling, loadUploadHistory])

  useEffect(() => {
    const controller = new AbortController()

    const loadModels = async () => {
      setModelsLoading(true)
      setModelsError(null)

      try {
        const response = await fetch(`${API_URL}/api/models`, { signal: controller.signal })
        if (!response.ok) {
          throw new Error(`Gagal memuat daftar model (${response.status})`)
        }

        const payload = await response.json()
        if (!Array.isArray(payload)) {
          throw new Error('Format daftar model dari backend tidak valid.')
        }

        setModels(payload)

        const firstModelId = payload[0]?.id ? String(payload[0].id) : ''
        setSelectedModel((prev) => {
          if (prev && payload.some((model) => String(model?.id || '') === prev)) {
            return prev
          }
          return firstModelId
        })

        if (!firstModelId) {
          setModelsError('Model belum terdeteksi. Backend akan mencoba best model otomatis jika tersedia.')
        }
      } catch (loadErr) {
        if (loadErr?.name === 'AbortError') {
          return
        }
        setModels([])
        setSelectedModel('')
        setModelsError(loadErr?.message || 'Gagal memuat daftar model lokal.')
      } finally {
        if (!controller.signal.aborted) {
          setModelsLoading(false)
        }
      }
    }

    loadModels()

    return () => {
      controller.abort()
    }
  }, [])

  useEffect(() => {
    return () => {
      if (xhrRef.current) {
        xhrRef.current.abort()
        xhrRef.current = null
      }
      stopProgressPolling()
    }
  }, [stopProgressPolling])

  useEffect(() => {
    if (!file) {
      setPreviewVideoUrl('')
      return undefined
    }

    const objectUrl = window.URL.createObjectURL(file)
    setPreviewVideoUrl(objectUrl)

    return () => {
      window.URL.revokeObjectURL(objectUrl)
    }
  }, [file])

  useEffect(() => {
    loadUploadHistory(false)
    const timer = window.setInterval(() => {
      loadUploadHistory(true)
    }, 3000)

    return () => {
      window.clearInterval(timer)
    }
  }, [loadUploadHistory])

  const handleFileChange = useCallback((event) => {
    if (event.target.files && event.target.files[0]) {
      setFile(event.target.files[0])
      setResult(null)
      setError(null)
      setVideoError(null)
      setDragActive(false)
      setActiveAnalysisId('')
    }
  }, [])

  const handleOpenFileDialog = useCallback(() => {
    if (!isProcessing && fileInputRef.current) {
      fileInputRef.current.click()
    }
  }, [isProcessing])

  const handleDropzoneKeyDown = useCallback((event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      handleOpenFileDialog()
    }
  }, [handleOpenFileDialog])

  const handleDragOver = useCallback((event) => {
    event.preventDefault()
    if (!isProcessing) {
      setDragActive(true)
    }
  }, [isProcessing])

  const handleDragLeave = useCallback((event) => {
    event.preventDefault()
    setDragActive(false)
  }, [])

  const handleDrop = useCallback((event) => {
    event.preventDefault()
    setDragActive(false)

    if (isProcessing) {
      return
    }

    const droppedFile = event.dataTransfer?.files?.[0]
    if (droppedFile) {
      setFile(droppedFile)
      setResult(null)
      setError(null)
      setVideoError(null)
      setActiveAnalysisId('')
    }
  }, [isProcessing])

  const handleSelectHistoryItem = useCallback((item) => {
    const normalizedResult = normalizeAnalysisResult(item)
    if (!normalizedResult || !normalizedResult.output_video) {
      return
    }

    setResult(normalizedResult)
    setActiveAnalysisId(String(item?.analysis_request_id || item?.id || ''))
    setVideoError(null)
    setError(null)
  }, [])

  useEffect(() => {
    if (isProcessing || file || result || activeAnalysisId || historyLoading) {
      return
    }

    const latestCompletedItem = historyItems.find((item) => item?.status === 'completed' && item?.output_video)
    if (latestCompletedItem) {
      handleSelectHistoryItem(latestCompletedItem)
    }
  }, [activeAnalysisId, file, historyItems, historyLoading, handleSelectHistoryItem, isProcessing, result])

  const handleAnalyze = useCallback(() => {
    if (!file) {
      setError('Silakan pilih video terlebih dahulu.')
      return
    }

    if (xhrRef.current) {
      xhrRef.current.abort()
      xhrRef.current = null
    }
    stopProgressPolling()

    const requestId = window.crypto?.randomUUID
      ? window.crypto.randomUUID()
      : `analysis-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`
    seenBackendStepsRef.current = new Set()

    setIsProcessing(true)
    setError(null)
    setResult(null)
    setVideoError(null)
    setActiveAnalysisId('')
    setProgressValue(0)
    setProgressLogs([
      '[FE] Menyiapkan request analisis.',
      `[FE] Konfigurasi: model ${selectedModel || 'best-otomatis'}, skeleton on, form good/bad, scoring OpenCV.`,
      '[FE] Mengunggah rekaman video.'
    ])

    const formData = new FormData()
    formData.append('video', file)
    formData.append('analysis_request_id', requestId)
    if (selectedModel) {
      formData.append('model_id', selectedModel)
    }

    const xhr = new window.XMLHttpRequest()
    xhrRef.current = xhr
    xhr.timeout = estimateUploadTimeoutMs(file.size)
    xhr.open('POST', `${API_URL}/api/analyze-video`, true)

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        const percent = Math.round((event.loaded / event.total) * 30)
        setProgressValue((prev) => Math.max(prev, percent))
        setProgressLogs((prev) => {
          const logs = [...prev]
          if (logs[logs.length - 1]?.startsWith('[FE] Unggah')) {
            logs[logs.length - 1] = `[FE] Unggah ${percent}%`
          } else {
            logs.push(`[FE] Unggah ${percent}%`)
          }
          return logs
        })
      }
    }

    xhr.upload.onloadend = () => {
      setProgressValue((prev) => Math.max(prev, 30))
      setProgressLogs((prev) => {
        if (prev.some((log) => log.includes('Pemrosesan server berjalan'))) {
          return prev
        }
        return [...prev, '[FE] Upload selesai. Pemrosesan backend berjalan, mohon tunggu.']
      })
      startProgressPolling(requestId)
    }

    xhr.onload = () => {
      xhrRef.current = null
      try {
        const rawText = xhr.responseText || ''
        let data = null
        try {
          data = JSON.parse(rawText)
        } catch {
          data = null
        }

        if (xhr.status === 202 || data?.status === 'processing') {
          setProgressValue((prev) => Math.max(prev, 35))
          setProgressLogs((prev) => [...prev, '[FE] Job diterima. Backend memproses di latar belakang.'])
          return
        }

        stopProgressPolling()
        setProgressValue((prev) => Math.max(prev, 95))
        setProgressLogs((prev) => [...prev, '[FE] Respons backend diterima. Menyusun ringkasan akhir.'])

        if (xhr.status < 200 || xhr.status >= 300 || data?.error) {
          setError(buildServerErrorMessage(xhr, data, rawText))
          if (data?.analysis_request_id) {
            setProgressLogs((prev) => [...prev, `[BE] Request ID: ${data.analysis_request_id}`])
          }
        } else {
          if (!data || typeof data !== 'object') {
            throw new Error(buildServerErrorMessage(xhr, data, rawText))
          }
          setProgressValue(100)
          setProgressLogs((prev) => [...prev, `[FE] Selesai. ${data.frames_processed || 0} frame berhasil dianalisis.`])
          setResult(normalizeAnalysisResult(data))
          setActiveAnalysisId(String(data.analysis_request_id || requestId))
          loadUploadHistory(true)
        }
      } catch (parseError) {
        setError(parseError.message || 'Koneksi bermasalah. Silakan coba lagi.')
      } finally {
        if (xhr.status !== 202) {
          setIsProcessing(false)
        }
      }
    }

    xhr.onerror = () => {
      stopProgressPolling()
      xhrRef.current = null
      setError('Koneksi bermasalah. Silakan coba lagi.')
      setIsProcessing(false)
    }

    xhr.ontimeout = () => {
      stopProgressPolling()
      xhrRef.current = null
      setError('Waktu upload/proses melebihi batas. Coba ulangi atau gunakan video yang lebih kecil.')
      setIsProcessing(false)
    }

    xhr.onabort = () => {
      stopProgressPolling()
      xhrRef.current = null
      setIsProcessing(false)
    }

    xhr.send(formData)
  }, [file, selectedModel, startProgressPolling, stopProgressPolling, loadUploadHistory])

  const handleVideoError = useCallback(() => {
    setVideoError('Video hasil belum dapat diputar di browser ini.')
  }, [])

  const currentFileName = file ? file.name : 'Belum pilih file'
  const currentFileSize = file ? formatBytes(file.size) : 'MP4, MOV, AVI, MKV, WEBM, M4V'

  return (
    <div className="vision-page">
      <div className="vision-header">
        <div className="vision-header-main">
          <button className="vision-back-btn" onClick={() => navigate('/')}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M19 12H5" /><polyline points="12 19 5 12 12 5" />
            </svg>
            Kembali
          </button>
          <div className="vision-heading">
            <h1 className="vision-title">Analisis Video</h1>
            <p className="vision-subtitle">Upload video lalu proses.</p>
          </div>
        </div>
        <div className={`vision-status-chip ${isProcessing ? 'processing' : 'idle'}`}>
          {isProcessing ? 'Memproses' : 'Siap'}
        </div>
      </div>

      <div className="vision-content">
        <div className="vision-shell">
          <section className="upload-container">
            <div className="panel-block">
              <h2 className="panel-title">Model</h2>
              <AnalysisConfig
                models={models}
                selectedModel={selectedModel}
                onModelChange={(event) => setSelectedModel(event.target.value)}
                modelsLoading={modelsLoading}
                disabled={isProcessing}
              />

              {modelsError && <div className="vision-error">{modelsError}</div>}
            </div>

            <div className="panel-block">
              <h2 className="panel-title">Video</h2>
              <div
                className={`file-dropzone ${dragActive ? 'drag-active' : ''} ${isProcessing ? 'disabled' : ''}`}
                role="button"
                tabIndex={0}
                onClick={handleOpenFileDialog}
                onKeyDown={handleDropzoneKeyDown}
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
              >
                <input
                  ref={fileInputRef}
                  className="file-input-hidden"
                  type="file"
                  accept="video/mp4,video/x-m4v,video/*"
                  onChange={handleFileChange}
                  disabled={isProcessing}
                />
                <div className="file-dropzone-icon">
                  <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                    <polyline points="17 8 12 3 7 8" />
                    <line x1="12" y1="3" x2="12" y2="15" />
                  </svg>
                </div>
                <div className="file-dropzone-title">
                  {dragActive ? 'Lepas di sini' : 'Tarik video ke sini'}
                </div>
                <div className="file-dropzone-subtitle">atau klik pilih file</div>
              </div>

              <div className="file-meta">
                <span className="file-name" title={currentFileName}>{currentFileName}</span>
                <span className="file-size">{currentFileSize}</span>
              </div>
            </div>

            <button
              className="btn btn-primary btn-block"
              onClick={handleAnalyze}
              disabled={!file || isProcessing || modelsLoading}
            >
              {isProcessing ? 'Memproses...' : 'Proses Video'}
            </button>

            {isProcessing && !result && (
              <ProgressBox progressValue={progressValue} progressLogs={progressLogs} />
            )}

            {error && <div className="vision-error">{error}</div>}

            <UploadHistoryPanel
              items={historyItems}
              isLoading={historyLoading}
              onSelectItem={handleSelectHistoryItem}
              activeRequestId={activeAnalysisId}
            />
          </section>

          <section className="result-shell">
            <ResultPanel
              result={result}
              apiUrl={API_URL}
              videoError={videoError}
              onVideoError={handleVideoError}
              previewVideoSrc={previewVideoUrl}
              previewLabel={file?.name || ''}
              isProcessing={isProcessing}
            />
          </section>
        </div>
      </div>
    </div>
  )
}

export default Vision
