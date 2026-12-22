export function Skeleton({ height = 16, width = "100%", style }) {
  return <div className="skeleton" aria-hidden="true" style={{ height, width, ...style }} />;
}
export function ProviderCardSkeleton() {
  return (
    <div className="card provider-card" aria-hidden="true">
      <div className="pc-body">
        <Skeleton height={52} width={52} style={{ borderRadius: 14 }} />
        <div className="grow stack" style={{ gap: 8 }}>
          <Skeleton height={18} width="55%" /><Skeleton height={13} width="85%" /><Skeleton height={13} width="40%" />
        </div>
      </div>
    </div>
  );
}
export const PageSkeleton = () => (
  <div className="stack" role="status" aria-label="Loading"><Skeleton height={150} style={{ borderRadius: 18 }} /><Skeleton height={110} style={{ borderRadius: 18 }} /><Skeleton height={110} style={{ borderRadius: 18 }} /></div>
);
