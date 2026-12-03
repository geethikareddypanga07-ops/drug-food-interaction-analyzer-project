import { Routes, Route } from 'react-router-dom';
import ScreeningStudioPage from './pages/ScreeningStudioPage';
import ExplorerPage from './pages/ExplorerPage';
import BatchPage from './pages/BatchPage';
import HistoryPage from './pages/Historypage';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<ScreeningStudioPage />} />
      <Route path="/analyze" element={<ScreeningStudioPage />} />
      <Route path="/explorer" element={<ExplorerPage />} />
      <Route path="/batch" element={<BatchPage />} />
      <Route path="/history" element={<HistoryPage />} />
      <Route path="*" element={<ScreeningStudioPage />} />
    </Routes>
  );
}
