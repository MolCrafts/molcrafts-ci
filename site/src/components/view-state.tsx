import { Button, makeStyles, tokens } from "@fluentui/react-components";

const useStyles = makeStyles({
  empty: {
    display: "flex",
    alignItems: "center",
    flexWrap: "wrap",
    gap: tokens.spacingHorizontalM,
  },
  emptyTitle: { maxWidth: "72ch" },
});
export function EmptyState({
  title,
  action,
  onAction,
}: {
  title: string;
} & ({ action: string; onAction: () => void } | { action?: never; onAction?: never })) {
  const s = useStyles();
  return (
    <section className={s.empty}>
      <p className={s.emptyTitle}>{title}</p>
      {onAction && (
        <Button size="small" onClick={() => onAction()}>
          {action}
        </Button>
      )}
    </section>
  );
}
