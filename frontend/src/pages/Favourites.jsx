import { Link } from "react-router-dom";
import ProviderCard from "../components/ProviderCard.jsx";
import { ProviderCardSkeleton } from "../components/Skeleton.jsx";
import { EmptyState, ErrorState } from "../components/States.jsx";
import { useGet, useTitle } from "../hooks/hooks.js";

export default function Favourites() {
  useTitle("Favourites");
  const fav = useGet("/favourites");
  const list = fav.data?.providers || [];
  return (
    <>
      <div className="page-head"><div><h1>Your favourites</h1><p className="muted">Pros you saved for quick rebooking.</p></div></div>
      {fav.loading && !fav.data && [0, 1].map((i) => <ProviderCardSkeleton key={i} />)}
      {fav.error && !fav.data && <ErrorState message={fav.error} onRetry={fav.reload} />}
      {fav.data && list.length === 0 && <EmptyState icon="heart" title="No favourites yet" action={<Link className="btn" to="/">Find a pro</Link>}>Tap the heart on any pro to save them here.</EmptyState>}
      {list.map((p, i) => <ProviderCard key={p.id} provider={p} index={i} onFavourite={(id, on) => { if (!on) fav.setData({ providers: list.filter((x) => x.id !== id) }); }} />)}
    </>
  );
}
