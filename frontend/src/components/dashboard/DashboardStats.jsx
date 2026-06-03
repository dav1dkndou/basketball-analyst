import BasketballIcon from '../icons/BasketballIcon.jsx'
import StatCard from './StatCard.jsx'
import { estimateFrameStats } from '../../config/researchScope.js'

function DashboardStats({ apiStatus, researchScope }) {
    const scope = researchScope?.scope ?? {}
    const frameStats = estimateFrameStats(
        scope.recommendedVideoDurationSeconds || 120,
        scope.sampleEveryNFrames || 5,
    )

    const statusText = apiStatus === 'connected'
        ? 'Aktif'
        : apiStatus === 'checking'
            ? 'Memeriksa'
            : 'Offline'

    const statusTone = apiStatus === 'connected'
        ? 'ok'
        : apiStatus === 'checking'
            ? 'wait'
            : 'down'

    return (
        <section className="stats-section">
            <div className="section-header">
                <h2>Ringkasan</h2>
                <p>Batas utama sistem secara singkat.</p>
            </div>
            <div className="stats-grid">
                <StatCard
                    icon={<BasketballIcon size={20} />}
                    label="Subjek"
                    value={scope.singlePlayerOnly !== false ? 'Satu Pemain' : 'Multi Pemain'}
                    color="linear-gradient(135deg, #E8611A, #ff8c42)"
                />
                <StatCard
                    icon={<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 0 0-3-3.87" /><path d="M16 3.13a4 4 0 0 1 0 7.75" /></svg>}
                    label="Fokus Teknik"
                    value={scope.shootingOnly !== false ? 'Shooting' : 'Multi Teknik'}
                    color="linear-gradient(135deg, #6366f1, #8b5cf6)"
                />
                <StatCard
                    icon={<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 20V10" /><path d="M12 20V4" /><path d="M6 20v-6" /></svg>}
                    label="Sampling"
                    value={`${frameStats.framesAnalyzed}/${frameStats.framesTotal}`}
                    color="linear-gradient(135deg, #14b8a6, #06d6a0)"
                />
                <StatCard
                    icon={<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="4" width="18" height="18" rx="2" ry="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" /></svg>}
                    label="Status"
                    value={<span className={`status-pill ${statusTone}`}>{statusText}</span>}
                    color="linear-gradient(135deg, #f59e0b, #fb923c)"
                />
            </div>
        </section>
    )
}

export default DashboardStats
