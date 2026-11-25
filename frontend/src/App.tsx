import { Component, type ErrorInfo, type ReactNode } from "react";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";
import { useEffect } from "react";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import { PublicLayout } from "@/layouts/PublicLayout";
import { AppLayout } from "@/layouts/AppLayout";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { Spinner } from "@/components/Feedback";
import { LandingPage } from "@/pages/LandingPage";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";
import { CitizenDashboard } from "@/pages/CitizenDashboard";
import { FacilityExplorer } from "@/pages/FacilityExplorer";
import { FacilityDetail } from "@/pages/FacilityDetail";
import { AnalyticsPage } from "@/pages/AnalyticsPage";
import { MapPage } from "@/pages/MapPage";
import { AdminPage } from "@/pages/AdminPage";
import { AdminImportPage } from "@/pages/AdminImportPage";
import { AdminVerificationPage } from "@/pages/AdminVerificationPage";
import { AdminComplaintsPage } from "@/pages/AdminComplaintsPage";
import { AdminUsersPage } from "@/pages/AdminUsersPage";
import { CitizenComplaintsPage } from "@/pages/CitizenComplaintsPage";
import { CitizenComplaintDetailPage } from "@/pages/CitizenComplaintDetailPage";
import { ComplaintSubmitPage } from "@/pages/ComplaintSubmitPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { HealthcarePage } from "@/pages/HealthcarePage";
import { TransportPage } from "@/pages/TransportPage";
import { GlobalSearchPage } from "@/pages/GlobalSearchPage";
import { AssistantPage } from "@/pages/AssistantPage";
import { AdminSourcesPage } from "@/pages/AdminSourcesPage";
import { AdminHealthcarePage } from "@/pages/AdminHealthcarePage";
import { AdminTransportPage } from "@/pages/AdminTransportPage";
import { CoveragePage } from "@/pages/CoveragePage";
import { NotFoundPage } from "@/pages/NotFoundPage";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

function AdaptiveLayout() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="container-page py-20">
        <Spinner label="Loading SevaTrack AI…" />
      </div>
    );
  }
  return user ? <AppLayout /> : <PublicLayout />;
}

class AppErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("SevaTrack UI error", error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="grid min-h-screen place-items-center bg-slate-50 px-4">
          <div className="card-pad max-w-md text-center">
            <h1 className="text-lg font-bold text-slate-900">Something unexpected happened</h1>
            <p className="mt-2 text-sm text-slate-600">
              The interface hit an error. Reload the page to continue. If it persists, check that the SevaTrack
              API is running.
            </p>
            <button type="button" className="btn-primary mt-5" onClick={() => window.location.reload()}>
              Reload application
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
    <AppErrorBoundary>
      <BrowserRouter>
        <AuthProvider>
          <ScrollToTop />
          <Routes>
            <Route element={<PublicLayout />}>
              <Route index element={<LandingPage />} />
              <Route path="login" element={<LoginPage />} />
              <Route path="register" element={<RegisterPage />} />
              <Route path="forgot-password" element={<ForgotPasswordPage />} />
              <Route path="reset-password" element={<ResetPasswordPage />} />
              <Route path="verify-email" element={<VerifyEmailPage />} />
            </Route>

            <Route element={<AdaptiveLayout />}>
              <Route path="search" element={<GlobalSearchPage />} />
              <Route path="assistant" element={<AssistantPage />} />
              <Route path="healthcare" element={<HealthcarePage />} />
              <Route path="transport" element={<TransportPage />} />
              <Route path="facilities" element={<FacilityExplorer />} />
              <Route path="facilities/:facilityId" element={<FacilityDetail />} />
              <Route path="map" element={<MapPage />} />
              <Route path="coverage" element={<CoveragePage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
            </Route>

            <Route element={<ProtectedRoute />}>
              <Route element={<AppLayout />}>
                <Route path="dashboard" element={<CitizenDashboard />} />
                <Route path="complaints" element={<CitizenComplaintsPage />} />
                <Route path="complaints/new" element={<ComplaintSubmitPage />} />
                <Route path="complaints/:complaintId" element={<CitizenComplaintDetailPage />} />
                <Route path="notifications" element={<NotificationsPage />} />
              </Route>
            </Route>

            <Route element={<ProtectedRoute adminOnly />}>
              <Route element={<AppLayout />}>
                <Route path="admin" element={<AdminPage />} />
                <Route path="admin/import" element={<AdminImportPage />} />
                <Route path="admin/verify" element={<AdminVerificationPage />} />
                <Route path="admin/complaints" element={<AdminComplaintsPage />} />
                <Route path="admin/users" element={<AdminUsersPage />} />
                <Route path="admin/sources" element={<AdminSourcesPage />} />
                <Route path="admin/healthcare" element={<AdminHealthcarePage />} />
                <Route path="admin/transport" element={<AdminTransportPage />} />
              </Route>
            </Route>

            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </AppErrorBoundary>
  );
}
