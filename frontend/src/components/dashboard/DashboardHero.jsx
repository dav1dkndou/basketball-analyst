import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import BasketballIcon from '../icons/BasketballIcon.jsx'
import { getUnsupportedTechniqueLabels } from '../../config/researchScope.js'

const HERO_WORDS = ['Cepat', 'Ringkas', 'Akurat']

function DashboardHero({ researchScope }) {
    const [wordIndex, setWordIndex] = useState(0)
    const scope = researchScope?.scope ?? {}
    const limitations = researchScope?.limitations ?? {}

    const videoEnvironment = scope.videoEnvironment || 'outdoor'
    const singlePlayerOnly = scope.singlePlayerOnly !== false
    const shootingOnly = scope.shootingOnly !== false
    const unsupportedLabels = getUnsupportedTechniqueLabels(limitations.notSupported || [])
    const filteredUnsupported = unsupportedLabels.filter((label) => label !== 'analisis multi-pemain')
    const hasExtraLimits = filteredUnsupported.length > 0

    useEffect(() => {
        const interval = window.setInterval(() => {
            setWordIndex((current) => (current + 1) % HERO_WORDS.length)
        }, 2400)

        return () => {
            window.clearInterval(interval)
        }
    }, [])

    return (
        <section className="hero home-hero">
            <div className="hero-content">
                <div className="hero-badge">
                    <span className="hero-badge-dot"></span>
                    Basketball Analyst
                    <span className="hero-badge-word">{HERO_WORDS[wordIndex]}</span>
                </div>
                <h1>
                    Analisis shooting dari video lapangan {videoEnvironment}.
                </h1>
                <p className="hero-subtitle">
                    Fokus pada {singlePlayerOnly ? 'satu pemain' : 'beberapa pemain'} dan {shootingOnly ? 'shooting ke ring' : 'analisis teknik campuran'}.
                    {hasExtraLimits ? ' Teknik lain di luar cakupan utama tidak dianalisis.' : ''}
                </p>
                <div className="hero-actions">
                    <Link to="/analysis" className="btn btn-primary">
                        Mulai Analisis
                    </Link>
                    <a href="#cakupan" className="btn btn-secondary">
                        Lihat Cakupan
                    </a>
                </div>
            </div>
            <div className="hero-visual">
                <div className="hero-ball-wrapper">
                    <div className="hero-ball">
                        <BasketballIcon size={180} />
                    </div>
                    <div className="hero-ring ring-1"></div>
                    <div className="hero-ring ring-2"></div>
                    <div className="hero-ring ring-3"></div>
                    <div className="hero-chip hero-chip-top">{singlePlayerOnly ? '1 Pemain' : 'Multi Pemain'}</div>
                    <div className="hero-chip hero-chip-right">{shootingOnly ? 'Shooting' : 'Multi Teknik'}</div>
                    <div className="hero-chip hero-chip-bottom">Sample 1/{scope.sampleEveryNFrames || 5}</div>
                </div>
            </div>
        </section>
    )
}

export default DashboardHero
