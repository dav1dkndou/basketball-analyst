import { Link } from 'react-router-dom'
import BasketballIcon from '../icons/BasketballIcon.jsx'

function AppNavbar({ apiStatus, pathname, onNavigateHome }) {
    const statusText = apiStatus === 'connected'
        ? 'Online'
        : apiStatus === 'checking'
            ? 'Memuat...'
            : 'Offline'

    return (
        <nav className="navbar">
            <div className="nav-brand" onClick={onNavigateHome} style={{ cursor: 'pointer' }}>
                <BasketballIcon size={32} />
                <span>Basketball Analyst</span>
            </div>
            <div className="nav-links">
                <Link to="/" className={`nav-link ${pathname === '/' ? 'active' : ''}`}>Beranda</Link>
                <Link to="/analysis" className={`nav-link ${pathname === '/analysis' ? 'active' : ''}`}>Analisis</Link>
            </div>
            <div className={`api-status ${apiStatus}`}>
                <span className="status-dot"></span>
                {statusText}
            </div>
        </nav>
    )
}

export default AppNavbar
