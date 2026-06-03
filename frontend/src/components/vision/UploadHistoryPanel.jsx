function formatBytes(bytes) {
    const value = Number(bytes || 0)
    if (!Number.isFinite(value) || value <= 0) {
        return '0 B'
    }

    const units = ['B', 'KB', 'MB', 'GB']
    let nextValue = value
    let unitIndex = 0

    while (nextValue >= 1024 && unitIndex < units.length - 1) {
        nextValue /= 1024
        unitIndex += 1
    }

    const decimals = nextValue >= 100 || unitIndex === 0 ? 0 : 1
    return `${nextValue.toFixed(decimals)} ${units[unitIndex]}`
}

function formatDateTime(epochMs) {
    const value = Number(epochMs || 0)
    if (!Number.isFinite(value) || value <= 0) {
        return '-'
    }
    return new Date(value).toLocaleString('id-ID')
}

function formatExpires(seconds) {
    const value = Number(seconds || 0)
    if (!Number.isFinite(value) || value <= 0) {
        return 'expired'
    }

    const minutes = Math.floor(value / 60)
    const remainSeconds = value % 60
    if (minutes <= 0) {
        return `${remainSeconds} detik`
    }
    return `${minutes}m ${remainSeconds}s`
}

function statusLabel(status) {
    const normalized = String(status || '').toLowerCase()
    if (normalized === 'completed') {
        return 'Selesai'
    }
    if (normalized === 'failed') {
        return 'Gagal'
    }
    return 'Diproses'
}

function UploadHistoryPanel({ items, isLoading, onSelectItem, activeRequestId }) {
    const list = Array.isArray(items) ? items : []

    return (
        <section className="upload-history-panel">
            <div className="upload-history-head">
                <h3>Riwayat Upload</h3>
                <span>{list.length} item</span>
            </div>

            {isLoading && list.length === 0 && (
                <div className="upload-history-empty">Memuat...</div>
            )}

            {!isLoading && list.length === 0 && (
                <div className="upload-history-empty">Belum ada data.</div>
            )}

            {list.length > 0 && (
                <div className="upload-history-list">
                    {list.map((item) => {
                        const outputVideoUrl = item?.output_video || ''
                        const isClickable = Boolean(outputVideoUrl)
                        const isActive = String(activeRequestId || '') === String(item.analysis_request_id || '')

                        return (
                            <button
                                type="button"
                                className={`upload-history-item ${isClickable ? 'is-clickable' : ''} ${isActive ? 'is-active' : ''}`}
                                key={item.id}
                                onClick={() => {
                                    if (isClickable && onSelectItem) {
                                        onSelectItem(item)
                                    }
                                }}
                                disabled={!isClickable}
                                aria-pressed={isActive}
                            >
                                <div className="upload-history-item-top">
                                    <div className="upload-history-file" title={item.original_filename || '-'}>
                                        {item.original_filename || '-'}
                                    </div>
                                    <span className={`upload-history-status status-${String(item.status || '').toLowerCase()}`}>
                                        {statusLabel(item.status)}
                                    </span>
                                </div>

                                <div className="upload-history-meta">
                                    <span>Dibuat: {formatDateTime(item.created_at_ms)}</span>
                                    <span>Auto hapus: {formatExpires(item.expires_in_seconds)}</span>
                                    <span>Input: {formatBytes(item.input_size)}</span>
                                    <span>Frame: {Number(item.frames_processed || 0)}</span>
                                    <span>Skor: {Number(item.shots_made || 0)}/{Number(item.shots_taken || 0)}</span>
                                </div>

                                {isClickable && (
                                    <div className="upload-history-link">
                                        Tampilkan di kanan
                                    </div>
                                )}

                                {item.error_message && (
                                    <div className="upload-history-error">{item.error_message}</div>
                                )}
                            </button>
                        )
                    })}
                </div>
            )}
        </section>
    )
}

export default UploadHistoryPanel
