import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import './App.css';
import DocumentsPage from './pages/DocumentsPage';
import GraphPage from './pages/GraphPage';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<DocumentsPage />} />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route path="/graph/:documentId" element={<GraphPage />} />
      </Routes>
    </Router>
  );
}

export default App;
