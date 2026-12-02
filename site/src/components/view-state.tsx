import {
  Accordion,
  AccordionHeader,
  AccordionItem,
  AccordionPanel,
  Button,
  MessageBar,
  MessageBarBody,
  makeStyles,
  tokens,
  typographyStyles,
} from "@fluentui/react-components";

const useStyles = makeStyles({
  empty: {
    display: "flex",
    alignItems: "center",
    flexWrap: "wrap",
    gap: tokens.spacingHorizontalM,
  },
  emptyTitle: { maxWidth: "72ch" },
  bar: {
    gridTemplateAreas: '"icon body details"',
    gridTemplateColumns: "auto minmax(0, 1fr) auto",
    gridTemplateRows: "auto",
    alignItems: "first baseline",
    paddingInline: tokens.spacingHorizontalM,
    paddingTop: tokens.spacingVerticalXS,
    paddingBottom: tokens.spacingVerticalXS,
    overflowWrap: "anywhere",
  },
  icon: { alignSelf: "start", minHeight: tokens.spacingVerticalXXXL },
  header: { gridArea: "details" },
  panel: {
    gridColumn: "2 / -1",
    minWidth: 0,
    margin: 0,
    marginTop: tokens.spacingVerticalXS,
  },
  diagnostics: {
    display: "grid",
    rowGap: tokens.spacingVerticalXS,
    overflowY: "auto",
    maxHeight: `calc(8 * ${tokens.lineHeightBase200})`,
    userSelect: "text",
    ...typographyStyles.body1,
  },
  technical: {
    ...typographyStyles.caption1,
    fontFamily: tokens.fontFamilyMonospace,
    whiteSpace: "pre-wrap",
  },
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
export function ErrorState({
  title,
  explanation,
  detail,
}: {
  title: string;
  explanation?: string;
  detail: string;
}) {
  const styles = useStyles();
  const diagnostic = detail
    .split(/\r?\n/)
    .filter((line) => line.trim())
    .join("\n");
  return (
    <Accordion collapsible>
      <AccordionItem value="details">
        <MessageBar
          intent="error"
          role="alert"
          layout="multiline"
          bottomReflowSpacer={null}
          icon={{ className: styles.icon }}
          className={styles.bar}
        >
          <MessageBarBody>{title}</MessageBarBody>
          <AccordionHeader className={styles.header} as="div" size="small" expandIconPosition="end">
            Details
          </AccordionHeader>
          <AccordionPanel className={styles.panel}>
            <div className={styles.diagnostics}>
              {explanation && <span>{explanation}</span>}
              {diagnostic && <code className={styles.technical}>{diagnostic}</code>}
            </div>
          </AccordionPanel>
        </MessageBar>
      </AccordionItem>
    </Accordion>
  );
}
