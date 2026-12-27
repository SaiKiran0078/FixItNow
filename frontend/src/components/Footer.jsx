import { Link } from "react-router-dom";
import { useAuth } from "../context/auth.jsx";
import Icon from "./Icon.jsx";

export default function Footer() {
  const { user } = useAuth();
  return (
    <footer className="footer site-footer no-print">
      <div className="footer-inner">
        <div>
          <Link to="/" className="brand"><span className="brand-mark" aria-hidden="true"><Icon name="wrench" size={18} /></span><span>FixIt<em>Now</em></span></Link>
          <p>Home services, from search to sorted.</p>
        </div>
        <nav aria-label="For customers">
          <h2>Customers</h2>
          <Link to="/#services">Browse services</Link>
          <Link to="/how-it-works">How it works</Link>
          <Link to={user ? "/quotes" : "/login"}>Request a quote</Link>
        </nav>
        <nav aria-label="For professionals">
          <h2>Professionals</h2>
          <Link to="/offer-service">List your service</Link>
          {!user && <Link to="/login">Log in</Link>}
          {user?.role === "provider" && <Link to="/earnings">Earnings</Link>}
        </nav>
        <nav aria-label="Your account">
          <h2>Account</h2>
          {user ? <Link to="/bookings">{user.role === "provider" ? "Jobs" : "My bookings"}</Link> : <Link to="/register">Sign up</Link>}
          {user?.role === "customer" && <Link to="/disputes">Support</Link>}
          {user && <Link to="/account">Settings</Link>}
        </nav>
      </div>
      <p className="footer-note">© {new Date().getFullYear()} FixItNow</p>
    </footer>
  );
}
