function BasketballIcon({ size = 24 }) {
    return (
        <svg width={size} height={size} viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
            <circle cx="32" cy="32" r="30" fill="#E8611A" stroke="#C44D10" strokeWidth="2" />
            <path d="M32 2C32 2 32 62 32 62" stroke="#fff" strokeWidth="1.5" />
            <path d="M2 32C2 32 62 32 62 32" stroke="#fff" strokeWidth="1.5" />
            <path d="M7 12C20 20 44 20 57 12" stroke="#fff" strokeWidth="1.5" />
            <path d="M7 52C20 44 44 44 57 52" stroke="#fff" strokeWidth="1.5" />
        </svg>
    )
}

export default BasketballIcon
