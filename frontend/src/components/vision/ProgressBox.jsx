function ProgressBox({ progressValue, progressLogs }) {
    return (
        <div className="progress-box">
            <div className="progress-box-header">
                <span>Progres Analisis (FE + BE)</span>
                <span>{progressValue}%</span>
            </div>
            <div className="progress-track">
                <div className="progress-fill" style={{ width: `${progressValue}%` }} />
            </div>
            <div className="progress-log-list">
                {progressLogs.map((log, index) => (
                    <div className="progress-log-item" key={`${index}-${log}`}>
                        <span className="progress-log-index">{index + 1}.</span>
                        <span>{log}</span>
                    </div>
                ))}
            </div>
        </div>
    )
}

export default ProgressBox
