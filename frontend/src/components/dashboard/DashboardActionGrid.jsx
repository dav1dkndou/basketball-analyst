import {
    estimateFrameStats,
    formatDurationMinutes,
    getEvaluationMetricLabels,
    getUnsupportedTechniqueLabels,
} from '../../config/researchScope.js'

function buildActionItems(researchScope) {
    const scope = researchScope?.scope ?? {}
    const limitations = researchScope?.limitations ?? {}
    const evaluationMetrics = researchScope?.evaluationMetrics ?? {}

    const durationSeconds = scope.recommendedVideoDurationSeconds || 120
    const durationText = formatDurationMinutes(durationSeconds)
    const sampleEveryNFrames = scope.sampleEveryNFrames || 5
    const minAttempts = scope.minimumRecommendedShootingAttempts || 10
    const videoEnvironment = scope.videoEnvironment || 'outdoor'
    const frameStats = estimateFrameStats(durationSeconds, sampleEveryNFrames)

    const metricLabels = getEvaluationMetricLabels(evaluationMetrics).join(', ')
    const unsupportedLabels = getUnsupportedTechniqueLabels(limitations.notSupported || [])
    const nonShootingLimitations = unsupportedLabels.filter((label) => label !== 'analisis multi-pemain')
    const nonShootingText = nonShootingLimitations.length > 0
        ? nonShootingLimitations.join(', ')
        : 'teknik non-shooting lainnya'

    return [
        {
            type: 'Cakupan',
            title: 'Input Video',
            text: `Gunakan video lapangan ${videoEnvironment} dengan durasi sekitar ${durationText}.`,
        },
        {
            type: 'Cakupan',
            title: 'Sampling Frame',
            text: `${frameStats.framesAnalyzed} dari ${frameStats.framesTotal} frame dianalisis (setiap ${sampleEveryNFrames} frame).`,
        },
        {
            type: 'Cakupan',
            title: 'Deteksi dan Tracking',
            text: 'Model mendeteksi person, basketball ring, basketball board, dan ball. OpenCV menghitung hasil shot.',
        },
        {
            type: 'Cakupan',
            title: 'Metrik Evaluasi Model',
            text: `Metrik utama: ${metricLabels}.`,
        },
        {
            type: 'Cakupan',
            title: 'Output Analisis Shooting',
            text: 'Output: total shot, shot masuk, dan persentase akurasi.',
        },
        {
            type: 'Cakupan',
            title: 'Protokol Percobaan',
            text: `Disarankan minimal ${minAttempts} kali shooting per sesi.`,
        },
        {
            type: 'Batasan',
            title: 'Batasan Subjek',
            text: scope.singlePlayerOnly !== false
                ? 'Fokus untuk satu pemain.'
                : 'Dapat dipakai untuk lebih dari satu pemain.',
        },
        {
            type: 'Batasan',
            title: 'Batasan Teknik',
            text: scope.shootingOnly !== false
                ? `Hanya untuk shooting ke ring. Tidak termasuk ${nonShootingText}.`
                : 'Mencakup lebih dari teknik shooting sesuai konfigurasi backend.',
        },
    ]
}

function DashboardActionGrid({ researchScope }) {
    const actionItems = buildActionItems(researchScope)

    return (
        <section className="action-section" id="cakupan">
            <div className="section-header compact">
                <h2>Cakupan Sistem</h2>
                <p>Ringkasan singkat penggunaan sistem.</p>
            </div>
            <div className="action-grid">
                {actionItems.map((item, index) => (
                    <article className="action-card" key={item.title}>
                        <div className="action-card-head">
                            <span className="action-step">{String(index + 1).padStart(2, '0')}</span>
                            <span className={`action-tag ${item.type === 'Batasan' ? 'limit' : 'scope'}`}>{item.type}</span>
                        </div>
                        <h3>{item.title}</h3>
                        <p>{item.text}</p>
                    </article>
                ))}
            </div>
        </section>
    )
}

export default DashboardActionGrid
