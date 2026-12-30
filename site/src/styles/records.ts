import { makeStyles, tokens, typographyStyles } from "@fluentui/react-components";

export const useRecordStyles = makeStyles({
  section: {
    display: "grid",
    alignContent: "start",
    minWidth: 0,
    gap: tokens.spacingVerticalXL,
  },
  secondary: { ...typographyStyles.caption1, color: tokens.colorNeutralForeground3 },
  heading: typographyStyles.subtitle2,
  commandDivider: { height: tokens.spacingVerticalXL, flexGrow: 0 },
  field: {
    gridTemplateColumns: "max-content minmax(0,1fr)",
    columnGap: tokens.spacingHorizontalS,
    maxWidth: "100%",
  },
  metadata: {
    display: "flex",
    flexWrap: "wrap",
    alignItems: "center",
    columnGap: tokens.spacingHorizontalL,
    rowGap: tokens.spacingVerticalS,
    color: tokens.colorNeutralForeground2,
    overflowWrap: "anywhere",
  },
  link: { display: "inline-flex", alignItems: "center", minHeight: "24px", minWidth: "24px" },
  factRow: {
    display: "flex",
    alignItems: "flex-end",
    flexWrap: "wrap",
    gap: tokens.spacingHorizontalL,
  },
  summary: { display: "flex", gap: tokens.spacingHorizontalM, marginInlineStart: "auto" },
  facts: {
    "& dt": { ...typographyStyles.caption1, color: tokens.colorNeutralForeground3 },

    display: "flex",
    flexWrap: "wrap",
    columnGap: tokens.spacingHorizontalXXXL,
    rowGap: tokens.spacingVerticalM,
  },
  value: { ...typographyStyles.body1Strong, fontVariantNumeric: "tabular-nums" },
  raw: {
    ...typographyStyles.caption1,
    fontFamily: tokens.fontFamilyMonospace,
    whiteSpace: "pre-wrap",
    overflowWrap: "anywhere",
  },
  code: { fontFamily: tokens.fontFamilyMonospace, overflowWrap: "anywhere" },
});
