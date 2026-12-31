import { Badge } from "@fluentui/react-components";
import {
  CheckmarkCircleFilled,
  ErrorCircleFilled,
  SubtractCircleRegular,
  WarningFilled,
} from "@fluentui/react-icons";
import { type DomainState, presentationOf } from "@/lib/record-summary";

const vocabulary = {
  Completed: { color: "success", Icon: CheckmarkCircleFilled, publication: "completed" },
  "No verdict": { color: "informative", Icon: SubtractCircleRegular, publication: "ready" },
  Failed: { color: "danger", Icon: ErrorCircleFilled, publication: "failed" },
  Warning: { color: "warning", Icon: WarningFilled, publication: "warning" },
  Unavailable: { color: "warning", Icon: WarningFilled, publication: "unavailable" },
  Draft: { color: "informative", Icon: SubtractCircleRegular, publication: "draft" },
} as const;

type Presentation = ReturnType<typeof presentationOf>;
function Status({ kind, label }: { kind: Presentation; label: string }) {
  const { color, Icon } = vocabulary[kind];
  return (
    <Badge size="large" appearance="ghost" color={color} icon={<Icon />}>
      {label}
    </Badge>
  );
}

export function StatusBadge({ state }: { state: DomainState }) {
  return <Status kind={presentationOf(state)} label={state} />;
}

export function PublicationSummary({ states }: { states: DomainState[] }) {
  const counts = new Map<Presentation, number>();
  for (const state of states) {
    const kind = presentationOf(state);
    counts.set(kind, (counts.get(kind) ?? 0) + 1);
  }
  return (Object.keys(vocabulary) as Presentation[]).map((kind) => {
    const count = counts.get(kind);
    return (
      count && <Status key={kind} kind={kind} label={`${count} ${vocabulary[kind].publication}`} />
    );
  });
}
