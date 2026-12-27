import { Suspense, lazy, useEffect } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./context/auth.jsx";
import Navbar from "./components/Navbar.jsx";
import Footer from "./components/Footer.jsx";
import ErrorBoundary from "./components/ErrorBoundary.jsx";
import Icon from "./components/Icon.jsx";
import { PageSkeleton } from "./components/Skeleton.jsx";
import Home from "./pages/Home.jsx";
import NotFound from "./pages/NotFound.jsx";

// Home ships in the first download; every other page loads when it is first opened.
const Login = lazy(() => import("./pages/Login.jsx"));
const Register = lazy(() => import("./pages/Register.jsx"));
const ProviderPage = lazy(() => import("./pages/ProviderPage.jsx"));
const Bookings = lazy(() => import("./pages/Bookings.jsx"));
const ProviderProfile = lazy(() => import("./pages/ProviderProfile.jsx"));
const Earnings = lazy(() => import("./pages/Earnings.jsx"));
const Favourites = lazy(() => import("./pages/Favourites.jsx"));
const Invoice = lazy(() => import("./pages/Invoice.jsx"));
const Account = lazy(() => import("./pages/Account.jsx"));
const Quotes = lazy(() => import("./pages/Quotes.jsx"));
const Tracking = lazy(() => import("./pages/Tracking.jsx"));
const VerificationReview = lazy(() => import("./pages/VerificationReview.jsx"));
const Messages = lazy(() => import("./pages/Messages.jsx"));
const Addresses = lazy(() => import("./pages/Addresses.jsx"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard.jsx"));
const Disputes = lazy(() => import("./pages/Disputes.jsx"));
const RefundHistory = lazy(() => import("./pages/RefundHistory.jsx"));
const HowItWorks = lazy(() => import("./pages/HowItWorks.jsx"));
const OfferService = lazy(() => import("./pages/OfferService.jsx"));


function MobileDock() {
  const { user } = useAuth();
  const savedPath = user?.role === "customer" ? "/favourites" : user?.role === "provider" ? "/quotes" : "/login";
  const profilePath = user ? (user.role === "provider" ? "/profile" : "/account") : "/login";
  return (
    <nav className="mobile-dock" aria-label="Quick navigation">
      <NavLink to="/" end aria-label="Home"><Icon name="house" size={19} /><span>Home</span></NavLink>
      <Link to="/#services" aria-label="Browse services"><Icon name="grid-2x2" size={19} /><span>Services</span></Link>
      <NavLink to={user ? "/bookings" : "/login"} className={({ isActive }) => user && isActive ? "active" : ""} aria-label="Bookings"><Icon name="calendar-days" size={19} /><span>Bookings</span></NavLink>
      <NavLink to={savedPath} className={({ isActive }) => user && isActive ? "active" : ""} aria-label={user?.role === "provider" ? "Quotes" : "Favourites"}>
        <Icon name={user?.role === "provider" ? "clipboard-list" : "heart"} size={19} />
        <span>{user?.role === "provider" ? "Quotes" : "Saved"}</span>
      </NavLink>
      <NavLink to={profilePath} className={({ isActive }) => user && isActive ? "active" : ""} aria-label="Profile"><Icon name="user-round" size={19} /><span>Profile</span></NavLink>
    </nav>
  );
}

/** Sends signed-out visitors to /login (remembering where they were going) and the wrong role home. */
function Protected({ role, children }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <PageSkeleton />;
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  if (role && user.role !== role) return <Navigate to="/" replace />;
  return children;
}

/** A new page starts at the top (the router keeps the old scroll position otherwise). */
function ScrollToTop() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) {
      const targetId = decodeURIComponent(hash.slice(1));
      window.requestAnimationFrame(() => document.getElementById(targetId)?.scrollIntoView({ behavior: "smooth", block: "start" }));
    } else {
      window.scrollTo(0, 0);
    }
  }, [pathname, hash]);
  return null;
}

export default function App() {
  const { pathname } = useLocation();
  return (
    <>
      <a href="#main" className="skip-link">Skip to content</a>
      <Navbar />
      <ScrollToTop />
      <main id="main" className="container">
        <ErrorBoundary key={pathname}>
          <Suspense fallback={<PageSkeleton />}>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/providers/:id" element={<ProviderPage />} />
            <Route path="/how-it-works" element={<HowItWorks />} />
            <Route path="/offer-service" element={<OfferService />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route path="/bookings" element={<Protected><Bookings /></Protected>} />
            <Route path="/disputes" element={<Protected><Disputes /></Protected>} />
            <Route path="/bookings/:id/refunds" element={<Protected role="customer"><RefundHistory /></Protected>} />
            <Route path="/bookings/:id/track" element={<Protected><Tracking /></Protected>} />
            <Route path="/quotes" element={<Protected><Quotes /></Protected>} />
            <Route path="/messages" element={<Protected><Messages /></Protected>} />
            <Route path="/addresses" element={<Protected role="customer"><Addresses /></Protected>} />
            <Route path="/internal/admin" element={<AdminDashboard />} />
            <Route path="/internal/verification-review" element={<VerificationReview />} />
            <Route path="/bookings/:id/invoice" element={<Protected><Invoice /></Protected>} />
            <Route path="/favourites" element={<Protected role="customer"><Favourites /></Protected>} />
            <Route path="/earnings" element={<Protected role="provider"><Earnings /></Protected>} />
            <Route path="/profile" element={<Protected role="provider"><ProviderProfile /></Protected>} />
            <Route path="/account" element={<Protected><Account /></Protected>} />
            <Route path="*" element={<NotFound />} />
          </Routes>
          </Suspense>
        </ErrorBoundary>
      </main>
      <MobileDock />
      <Footer />
    </>
  );
}
