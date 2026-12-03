import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import AlgoTradingPage from "./pages/AlgoTradingPage";
import AlertsCopilotPage from "./pages/AlertsCopilotPage";
import ChartReplayPage from "./pages/ChartReplayPage";
import DashboardPage from "./pages/DashboardPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import PaperTradingPage from "./pages/PaperTradingPage";
import PredictionsPage from "./pages/PredictionsPage";
import RegisterPage from "./pages/RegisterPage";
import StockAnalysisPage from "./pages/StockAnalysisPage";

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F6F7FB] text-sm text-[#52506B] dark:bg-[#080712] dark:text-[#A5A1C2]">
        Initializing Invexia Terminal...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

class TerminalErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Unexpected rendering error." };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-[#F6F7FB] p-6 text-[#141126] dark:bg-[#080712] dark:text-[#F4F3FA]">
          <div className="max-w-md rounded-2xl border border-rose-300 bg-white p-6 shadow-xl dark:border-rose-500/40 dark:bg-[#100E20]">
            <h1 className="text-lg font-extrabold text-rose-600 dark:text-rose-400">
              Invexia Terminal Recovery
            </h1>
            <p className="mt-2 font-mono text-xs text-[#52506B] dark:text-[#A5A1C2]">
              {this.state.message}
            </p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-4 rounded-xl bg-[#3F5BD9] px-4 py-2 text-xs font-bold text-white"
            >
              Reload Page
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  return (
    <TerminalErrorBoundary>
      <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <DashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/stocks"
              element={
                <ProtectedRoute>
                  <Navigate to="/stocks/RELIANCE" replace />
                </ProtectedRoute>
              }
            />
            <Route
              path="/stocks/:symbol"
              element={
                <ProtectedRoute>
                  <StockAnalysisPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/replay"
              element={
                <ProtectedRoute>
                  <ChartReplayPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/paper"
              element={
                <ProtectedRoute>
                  <PaperTradingPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/predictions"
              element={
                <ProtectedRoute>
                  <PredictionsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/algo"
              element={
                <ProtectedRoute>
                  <AlgoTradingPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/assistant"
              element={
                <ProtectedRoute>
                  <AlertsCopilotPage />
                </ProtectedRoute>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
    </TerminalErrorBoundary>
  );
}
