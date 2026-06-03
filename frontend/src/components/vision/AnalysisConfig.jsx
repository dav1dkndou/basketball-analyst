import ModelSelector from './ModelSelector.jsx'

function AnalysisConfig({
    models,
    selectedModel,
    onModelChange,
    modelsLoading,
    disabled,
}) {
    return (
        <>
            <div className="analysis-config-grid analysis-config-grid-single">
                <ModelSelector
                    models={models}
                    selectedModel={selectedModel}
                    onChange={onModelChange}
                    disabled={disabled || modelsLoading}
                    label="Model:"
                />
            </div>

            <div className="detector-note detector-note-ready">
                Skeleton selalu aktif. Form good/bad juga dianalisis.
            </div>
        </>
    )
}

export default AnalysisConfig
