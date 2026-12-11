// When the chosen generator's builds for today are used up: whose limit it was, when it resets (in the visitor's
// own time zone), and a one-click switch to the other generator if that one still has builds left.
import { resetTime } from "../limits.js";

export default function LimitNotice({ quota, label, other, onSwitch }) {
  if (!quota?.exhausted) return null;
  const time = resetTime(quota.resetAt);
  return (
    <div className="limit-notice small" role="note" aria-label="Daily limit">
      <p>
        {quota.exhausted === "user"
          ? <>You&apos;ve used today&apos;s {quota.max} {label} builds.</>
          : <>Today&apos;s {label} builds are used up for everyone{quota.globalMax ? ` (${quota.globalMax} in all)` : ""}.</>}
        {" "}{time ? `They reset at ${time}.` : "They reset tomorrow."}
      </p>
      {other && (
        <p>
          {other.label} is still available.{" "}
          <button type="button" className="link" onClick={onSwitch}>Use {other.label}</button>
        </p>
      )}
    </div>
  );
}
