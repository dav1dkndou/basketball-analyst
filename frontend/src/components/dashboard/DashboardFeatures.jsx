import FeatureCard from './FeatureCard.jsx'

const FEATURES = [
    {
        title: 'Object Detection',
        description: 'Detect objects in each video frame using YOLO and visualize bounding boxes in the browser.',
        icon: <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12" /></svg>,
    },
    {
        title: 'Confidence Control',
        description: 'Tune detection confidence in real time to reduce false positives in your footage.',
        icon: <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><circle cx="12" cy="12" r="6" /><circle cx="12" cy="12" r="2" /></svg>,
    },
    {
        title: 'OpenCV Preprocess (Optional)',
        description: 'Optionally apply simple OpenCV preprocessing on the server (e.g., CLAHE/blur) before running YOLO.',
        icon: <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="4" y="4" width="16" height="16" rx="2" /><path d="M9 9h6v6H9z" /><path d="M9 1v3" /><path d="M15 1v3" /><path d="M9 20v3" /><path d="M15 20v3" /><path d="M20 9h3" /><path d="M20 14h3" /><path d="M1 9h3" /><path d="M1 14h3" /></svg>,
    },
    {
        title: 'Local-first',
        description: 'Works with your camera/video input without requiring hardcoded match or league data.',
        icon: <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18" /><path d="M9 21V9" /></svg>,
    },
    {
        title: 'Video Tracking',
        description: 'Process player basketball shooting mechanics accurately by tracking trajectory.',
        icon: <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" /></svg>,
    },
    {
        title: 'Lazy Model Switch',
        description: 'Select YOLO model to process videos intelligently without pre-allocation overhead.',
        icon: <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="8" r="6" /><path d="M15.477 12.89L17 22l-5-3-5 3 1.523-9.11" /></svg>,
    },
]

function DashboardFeatures() {
    return (
        <section className="features-section">
            <div className="section-header">
                <h2>Powerful Features</h2>
                <p>Focused tools for single-player video analysis</p>
            </div>
            <div className="features-grid">
                {FEATURES.map((feature) => (
                    <FeatureCard
                        key={feature.title}
                        icon={feature.icon}
                        title={feature.title}
                        description={feature.description}
                    />
                ))}
            </div>
        </section>
    )
}

export default DashboardFeatures
