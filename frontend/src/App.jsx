import './App.css'
import './styles/admin.css'
import './styles/admin-patterns.css'
import AppRouter from './app/App'
import { AuthProvider } from './auth/AuthContext'

function App() {
  return (
    <AuthProvider>
      <div className="app">
        <AppRouter />
      </div>
    </AuthProvider>
  )
}

export default App
