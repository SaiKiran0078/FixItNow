import { useEffect } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./context/auth.jsx";
import Navbar from "./components/Navbar.jsx";
import Footer from "./components/Footer.jsx";
import ErrorBoundary from "./components/ErrorBoundary.jsx";
import Icon from "./components/Icon.jsx";
import { PageSkeleton } from "./components/Skeleton.jsx";
import Home from "./pages/Home.jsx";
import Login from "./pages/Login.jsx";
import Register from "./pages/Register.jsx";
import ProviderPage from "./pages/ProviderPage.jsx";
import Bookings from "./pages/Bookings.jsx";
import ProviderProfile from "./pages/ProviderProfile.jsx";
import Earnings from "./pages/Earnings.jsx";
import Favourites from "./pages/Favourites.jsx";
import Invoice from "./pages/Invoice.jsx";
import Account from "./pages/Account.jsx";
import NotFound from "./pages/NotFound.jsx";
import Quotes from "./pages/Quotes.jsx";
import Tracking from "./pages/Tracking.jsx";
import VerificationReview from "./pages/VerificationReview.jsx";
import Messages from "./pages/Messages.jsx";
import Addresses from "./pages/Addresses.jsx";
import AdminDashboard from "./pages/AdminDashboard.jsx";
import Disputes from "./pages/Disputes.jsx";
import RefundHistory from "./pages/RefundHistory.jsx";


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
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/providers/:id" element={<ProviderPage />} />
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
        </ErrorBoundary>
      </main>
      <MobileDock />
      <Footer />
    </>
  );
}
