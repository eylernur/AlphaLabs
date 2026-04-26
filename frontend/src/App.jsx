import { Routes, Route, Navigate } from 'react-router-dom'
import { Suspense, lazy } from 'react'
import Header from './components/layout/Header'

const SingleMode = lazy(() => import('./pages/SingleMode'))
const PIMode = lazy(() => import('./pages/PIMode'))
const Library = lazy(() => import('./pages/Library'))

function PageLoader() {
  return (
    <div className="flex items-center justify-center min-h-[50vh]">
      <div className="w-6 h-6 rounded-full border-2 border-gray-300 border-t-gray-700 animate-spin" />
    </div>
  )
}

export default function App() {
  return (
    <div className="min-h-screen bg-gray-50 text-gray-900">
      <Header />
      <main className="px-4 py-8">
        <Suspense fallback={<PageLoader />}>
          <Routes>
            <Route path="/" element={<SingleMode />} />
            <Route path="/pi" element={<PIMode />} />
            <Route path="/library" element={<Library />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </main>
    </div>
  )
}
