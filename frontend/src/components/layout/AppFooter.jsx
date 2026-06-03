import BasketballIcon from '../icons/BasketballIcon.jsx'

function AppFooter() {
    return (
        <footer className="footer">
            <div className="footer-content">
                <div className="footer-brand">
                    <BasketballIcon size={28} />
                    <span>Basketball Analyst</span>
                </div>
                <p className="footer-text">
                    © 2026 Basketball Analyst
                </p>
            </div>
        </footer>
    )
}

export default AppFooter
