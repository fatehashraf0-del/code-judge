import { PROBLEM_STATUS, verdictInfo } from "../format";

export function VerdictBadge({ verdict }) {
  const info = verdictInfo(verdict);
  return (
    <span className={`badge ${info.tone}`}>
      <span aria-hidden="true">{info.icon}</span> {info.label}
    </span>
  );
}

export function StatusBadge({ status = "not_attempted" }) {
  const info = PROBLEM_STATUS[status] ?? PROBLEM_STATUS.not_attempted;
  return (
    <span className={`badge ${info.tone}`}>
      <span aria-hidden="true">{info.icon}</span> {info.label}
    </span>
  );
}
