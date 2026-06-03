const DEFAULT_DURATION_SECONDS = 120
const DEFAULT_SAMPLE_EVERY_N = 5
const DEFAULT_MIN_ATTEMPTS = 10

export const DEFAULT_RESEARCH_SCOPE = {
    scope: {
        singlePlayerOnly: true,
        shootingOnly: true,
        videoEnvironment: 'outdoor',
        recommendedVideoDurationSeconds: DEFAULT_DURATION_SECONDS,
        sampleEveryNFrames: DEFAULT_SAMPLE_EVERY_N,
        minimumRecommendedShootingAttempts: DEFAULT_MIN_ATTEMPTS,
    },
    limitations: {
        notSupported: [
            'multi-player-analysis',
            'dribbling-analysis',
            'passing-analysis',
            'other-non-shooting-techniques',
        ],
    },
    evaluationMetrics: {
        precision: null,
        recall: null,
        f1_score: null,
        map: null,
        note: '',
    },
}

function pickBoolean(value, fallback) {
    return typeof value === 'boolean' ? value : fallback
}

function pickPositiveNumber(value, fallback) {
    const parsed = Number(value)
    return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback
}

function pickString(value, fallback) {
    return typeof value === 'string' && value.trim() ? value.trim() : fallback
}

function pickFiniteNumber(value, fallback = null) {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : fallback
}

export function normalizeResearchScope(payload) {
    const fallback = DEFAULT_RESEARCH_SCOPE
    const scope = payload?.scope ?? {}
    const limitations = payload?.limitations ?? {}
    const evaluationMetrics = payload?.evaluation_metrics ?? payload?.evaluationMetrics ?? {}
    const normalizedMap = pickFiniteNumber(
        evaluationMetrics.map ?? evaluationMetrics.map50_95 ?? evaluationMetrics.map50,
        fallback.evaluationMetrics.map,
    )

    return {
        scope: {
            singlePlayerOnly: pickBoolean(scope.single_player_only, fallback.scope.singlePlayerOnly),
            shootingOnly: pickBoolean(scope.shooting_only, fallback.scope.shootingOnly),
            videoEnvironment: pickString(scope.video_environment, fallback.scope.videoEnvironment),
            recommendedVideoDurationSeconds: pickPositiveNumber(
                scope.recommended_video_duration_seconds,
                fallback.scope.recommendedVideoDurationSeconds,
            ),
            sampleEveryNFrames: pickPositiveNumber(
                scope.sample_every_n_frames,
                fallback.scope.sampleEveryNFrames,
            ),
            minimumRecommendedShootingAttempts: pickPositiveNumber(
                scope.minimum_recommended_shooting_attempts,
                fallback.scope.minimumRecommendedShootingAttempts,
            ),
        },
        limitations: {
            notSupported: Array.isArray(limitations.not_supported)
                ? limitations.not_supported
                : fallback.limitations.notSupported,
        },
        evaluationMetrics: {
            ...fallback.evaluationMetrics,
            ...(typeof evaluationMetrics === 'object' && evaluationMetrics !== null ? evaluationMetrics : {}),
            map: normalizedMap,
        },
    }
}

export function estimateFrameStats(durationSeconds, sampleEveryNFrames, assumedFps = 30) {
    const framesTotal = Math.max(1, Math.round(durationSeconds * assumedFps))
    const framesAnalyzed = Math.max(1, Math.ceil(framesTotal / sampleEveryNFrames))

    return {
        framesTotal,
        framesAnalyzed,
    }
}

export function formatDurationMinutes(durationSeconds) {
    const minutes = durationSeconds / 60
    if (Number.isInteger(minutes)) {
        return `${minutes} menit`
    }
    return `${minutes.toFixed(1)} menit`
}

const LIMITATION_LABELS = {
    'multi-player-analysis': 'analisis multi-pemain',
    'dribbling-analysis': 'dribbling',
    'passing-analysis': 'passing',
    'other-non-shooting-techniques': 'teknik non-shooting lainnya',
}

export function getUnsupportedTechniqueLabels(notSupported = []) {
    return notSupported.map((item) => {
        if (LIMITATION_LABELS[item]) {
            return LIMITATION_LABELS[item]
        }

        return String(item)
            .replace(/-/g, ' ')
            .replace(/\s+/g, ' ')
            .trim()
    })
}

const METRIC_LABELS = {
    precision: 'Precision',
    recall: 'Recall',
    f1_score: 'F1-score',
    map: 'mean Average Precision (mAP)',
}

export function getEvaluationMetricLabels(evaluationMetrics = {}) {
    const detected = Object.keys(METRIC_LABELS)
        .filter((key) => Object.prototype.hasOwnProperty.call(evaluationMetrics, key))
        .map((key) => METRIC_LABELS[key])

    return detected.length > 0
        ? detected
        : ['Precision', 'Recall', 'F1-score', 'mAP']
}