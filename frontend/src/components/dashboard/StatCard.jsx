function StatCard({ icon, label, value, color }) {
    return (
        <div className="stat-card">
            <div className="stat-icon" style={{ background: color }}>
                {icon}
            </div>
            <div className="stat-info">
                <span className="stat-value">{value}</span>
                <span className="stat-label">{label}</span>
            </div>
        </div>
    )
}

export default StatCard
