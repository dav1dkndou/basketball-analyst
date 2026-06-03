function ModelSelector({
    models,
    selectedModel,
    onChange,
    disabled,
    label = 'Model YOLO:',
}) {
    const hasModels = Array.isArray(models) && models.length > 0

    return (
        <div className="model-selector">
            <label>{label}</label>
            <select value={selectedModel} onChange={onChange} disabled={disabled || !hasModels}>
                {!hasModels && <option value="">Tidak ada model</option>}
                {hasModels && models.map((model) => (
                    <option key={model.id} value={model.id}>{model.name}</option>
                ))}
            </select>
        </div>
    )
}

export default ModelSelector
