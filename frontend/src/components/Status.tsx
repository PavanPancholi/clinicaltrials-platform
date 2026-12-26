import { label } from "../lib/labels";

const TONE: Record<string, string> = {
  RECRUITING: "open",
  NOT_YET_RECRUITING: "soon",
  ENROLLING_BY_INVITATION: "soon",
  ACTIVE_NOT_RECRUITING: "soon",
  SUSPENDED: "stopped",
  TERMINATED: "stopped",
  WITHDRAWN: "stopped",
};

export function Status({ status }: { status: string }) {
  return <span className={`status ${TONE[status] ?? "closed"}`}>{label(status)}</span>;
}
