import { Link, Tooltip } from "@fluentui/react-components";
import { OpenRegular } from "@fluentui/react-icons";
import type { JSX } from "react";

import { useRecordStyles } from "@/styles/records";

interface RunLinkProps {
  /** `owner/name`, as the manifest records it. */
  repository: string | undefined;
  /** The workflow run id the producer published under. */
  run: number | null | undefined;
  label?: string;
}

export function RunLink({
  repository,
  run,
  label = "Open workflow run",
}: RunLinkProps): JSX.Element {
  const styles = useRecordStyles();
  if (!repository || run == null) {
    return <span>—</span>;
  }

  return (
    <Tooltip content={label} relationship="description">
      <Link
        aria-label={label}
        className={styles.link}
        href={`https://github.com/${repository}/actions/runs/${run}`}
        target="_blank"
        rel="noreferrer"
      >
        <OpenRegular />
      </Link>
    </Tooltip>
  );
}
