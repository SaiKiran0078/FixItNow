import { Link } from "react-router-dom";
import { EmptyState } from "../components/States.jsx";
import { useTitle } from "../hooks/hooks.js";

export default function NotFound() {
  useTitle("Page not found");
  return <EmptyState icon="search" title="We could not find that page" action={<Link className="btn" to="/">Back to search</Link>}>The link may be old, or the page may have moved.</EmptyState>;
}
