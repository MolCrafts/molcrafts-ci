import { Link } from "@fluentui/react-components";
import type { JSX } from "react";
import { shortCommit } from "@/lib/snapshot-data";

import { useRecordStyles } from "@/styles/records";

interface CommitLinkProps {
  /** `owner/name`, as the manifest records it. */
  repository: string | undefined;
  commit: string | undefined;
}

export function CommitLink({ repository, commit }: CommitLinkProps): JSX.Element {
  const styles = useRecordStyles();
  const content = <code className={styles.code}>{shortCommit(commit)}</code>;

  if (!repository || !commit) {
    return content;
  }

  return (
    <Link
      className={styles.link}
      href={`https://github.com/${repository}/commit/${commit}`}
      target="_blank"
      rel="noreferrer"
      title={`${repository}@${commit}`}
    >
      {content}
    </Link>
  );
}
