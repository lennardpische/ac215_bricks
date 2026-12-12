// "2 of 3 Claude builds left today", under the generator choice. Nothing when the API reports no limits.
export default function QuotaLine({ quota, label }) {
  if (!quota) return null;
  const fewerForEveryone = quota.globalLeft !== null && quota.globalLeft < quota.left;
  return (
    <p className="quota muted small" aria-live="polite">
      {quota.left} of {quota.max} {label} builds left today
      {fewerForEveryone && <>, and only {quota.globalLeft} left for everyone</>}.
    </p>
  );
}
