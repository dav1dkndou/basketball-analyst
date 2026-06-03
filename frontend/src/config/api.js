export const API_URL = import.meta.env.VITE_API_URL || (
    window.location.hostname === 'localhost'
        ? 'http://localhost:5050'
        : window.location.origin
)
