function ResultPanel({ result, apiUrl, videoError, onVideoError, previewVideoSrc, previewLabel, isProcessing }) {
    const hasResult = Boolean(result && result.output_video)
    const videoSrc = hasResult
        ? (result.output_video.startsWith('http') ? result.output_video : `${apiUrl}${result.output_video}`)
        : previewVideoSrc

    const shotsTaken = hasResult ? (Number(result.shots_taken) || 0) : 0
    const shotsMade = hasResult ? (Number(result.shots_made) || 0) : 0
    const accuracy = hasResult && shotsTaken > 0
        ? Math.round((shotsMade / shotsTaken) * 100)
        : 0
    const formAnalysis = hasResult ? (result?.form_analysis || {}) : {}
    const formLabel = formAnalysis.label || (hasResult ? 'NO POSE' : '-')
    const title = hasResult ? 'Hasil analisis' : (videoSrc ? 'Preview video' : 'Video tampil di kanan')
    const statusText = hasResult
        ? null
        : (videoSrc
            ? `Video ${previewLabel || 'yang diupload'} sedang dianalisis. Hasil akan tampil otomatis di sini.`
            : 'Pilih hasil terbaru atau klik riwayat upload untuk menampilkannya di sini.')

    return (
        <div className="result-container">
            <div className="result-headline">
                <h3>{title}</h3>
            </div>
            {videoSrc ? (
                <video
                    src={videoSrc}
                    controls
                    autoPlay={!videoError}
                    playsInline
                    preload="metadata"
                    className="processed-video"
                    onError={onVideoError}
                />
            ) : (
                <div className="result-placeholder result-placeholder-compact">
                    <div className="placeholder-orb" />
                    <h3>{title}</h3>
                    <p>{statusText}</p>
                </div>
            )}
            {videoError && (
                <div className="vision-error">
                    {videoError}
                </div>
            )}
            {hasResult ? (
                <div className="stats-panel">
                    <div className="result-stat-box">
                        <span className="result-stat-label">Akurasi shooting</span>
                        <span className="result-stat-value">{accuracy}%</span>
                    </div>
                    <div className="result-stat-box">
                        <span className="result-stat-label">Shot taken</span>
                        <span className="result-stat-value">{shotsTaken}</span>
                    </div>
                    <div className="result-stat-box">
                        <span className="result-stat-label">Shot made</span>
                        <span className="result-stat-value">{shotsMade}</span>
                    </div>
                    <div className="result-stat-box">
                        <span className="result-stat-label">Form</span>
                        <span className="result-stat-value">{formLabel}</span>
                    </div>
                </div>
            ) : isProcessing ? (
                <div className="result-viewer-note">
                    Proses analisis masih berjalan. Video preview sudah ditampilkan di kanan.
                </div>
            ) : null}
        </div>
    )
}

export default ResultPanel
