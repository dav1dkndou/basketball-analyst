function ManualHoopRoi({ manualHoop, onChange, disabled }) {
    return (
        <div className="manual-roi-box">
            <div className="manual-roi-title">Area Ring Manual (persen)</div>
            <div className="manual-roi-grid">
                <label>
                    X
                    <input type="number" min="0" max="100" value={manualHoop.x} onChange={(event) => onChange('x', Number(event.target.value))} disabled={disabled} />
                </label>
                <label>
                    Y
                    <input type="number" min="0" max="100" value={manualHoop.y} onChange={(event) => onChange('y', Number(event.target.value))} disabled={disabled} />
                </label>
                <label>
                    Lebar
                    <input type="number" min="1" max="100" value={manualHoop.w} onChange={(event) => onChange('w', Number(event.target.value))} disabled={disabled} />
                </label>
                <label>
                    Tinggi
                    <input type="number" min="1" max="100" value={manualHoop.h} onChange={(event) => onChange('h', Number(event.target.value))} disabled={disabled} />
                </label>
            </div>
        </div>
    )
}

export default ManualHoopRoi
