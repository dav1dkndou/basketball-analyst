import DashboardHero from '../components/dashboard/DashboardHero.jsx'
import DashboardStats from '../components/dashboard/DashboardStats.jsx'
import DashboardActionGrid from '../components/dashboard/DashboardActionGrid.jsx'

function DashboardPage({ apiStatus, researchScope }) {
    return (
        <main className="dashboard-page">
            <DashboardHero researchScope={researchScope} />
            <DashboardStats apiStatus={apiStatus} researchScope={researchScope} />
            <DashboardActionGrid researchScope={researchScope} />
        </main>
    )
}

export default DashboardPage
