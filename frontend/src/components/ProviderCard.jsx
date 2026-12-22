import { Link } from "react-router-dom";
import Avatar from "./Avatar.jsx";
import Stars from "./Stars.jsx";
import Icon from "./Icon.jsx";
import FavouriteButton from "./FavouriteButton.jsx";
import { money, pluralize } from "../lib/format.js";

export default function ProviderCard({ provider: p, active, onHover, index = 0, onFavourite }) {
  const top = p.rating != null && p.rating >= 4.5 && p.reviewCount >= 3;
  return (
    <article id={`provider-${p.id}`} className={`card provider-card ${active ? "active" : ""}`} style={{ animationDelay: `${Math.min(index, 8) * 40}ms` }}
      onMouseEnter={() => onHover?.(p.id)} onMouseLeave={() => onHover?.(null)} onFocus={() => onHover?.(p.id)} onBlur={() => onHover?.(null)}>
      <div className="pc-body">
        <Avatar name={p.name} />
        <div className="grow">
          <div className="row between top">
            <div>
              <h3><Link to={`/providers/${p.id}`} className="stretched">{p.name}</Link></h3>
              <p className="small muted">{p.category.icon} {p.category.name}</p>
            </div>
            <div className="right price-box">
              <div className="price">{money(p.hourlyRateMinor)}<span className="muted small">/hr</span></div>
              <FavouriteButton providerId={p.id} initial={p.favourite} onChange={(v) => onFavourite?.(p.id, v)} />
            </div>
          </div>
          <p className="muted pc-headline">{p.headline}</p>
          <div className="row wrap small muted meta-row">
            {p.rating != null
              ? <span className="row tight"><Stars value={p.rating} size={14} /> <b className="ink">{p.rating}</b> ({p.reviewCount})</span>
              : <span className="chip">New</span>}
            <span className="row tight"><Icon name="pin" size={14} />{p.city}{p.distanceKm != null && ` · ${p.distanceKm} km`}</span>
            {p.experienceYears > 0 && <span>{pluralize(p.experienceYears, "yr")} exp.</span>}
            {p.jobsCompleted > 0 && <span>{pluralize(p.jobsCompleted, "job")} done</span>}
            {p.verified && <span className="chip verified-chip"><Icon name="shield-check" size={12}/> Verified professional</span>}
            {top && <span className="chip accent">Top rated</span>}
          </div>
        </div>
      </div>
      <div className="provider-card-actions"><Link className="btn btn-outline btn-sm" to={`/providers/${p.id}`}>View profile</Link><Link className="btn btn-accent btn-sm" to={`/providers/${p.id}`}>Book now <Icon name="arrow-right" size={14}/></Link></div>
    </article>
  );
}
