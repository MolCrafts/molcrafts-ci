import { Link } from "@fluentui/react-components";
import { openRecord } from "@/lib/open-record";
import { formatHash, mergeUrlState } from "@/lib/url-state";
import { useUrlState } from "@/lib/use-url-state";
import { pluginForRecord } from "@/plugins/registry";
import { useRecordStyles } from "@/styles/records";

export function RecordLink({ record }: { record: string }) {
  const styles = useRecordStyles();
  const [url, setUrl] = useUrlState();
  const target = openRecord(record);
  if (!target) return <span>{record}</span>;
  const navigate = (event: React.MouseEvent<HTMLAnchorElement>) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    setUrl(target);
    document.getElementById(`tab-${target.tab}`)?.focus();
  };
  return (
    <Link
      appearance="subtle"
      className={styles.link}
      href={formatHash(mergeUrlState(url, target))}
      onClick={navigate}
    >
      <strong>{pluginForRecord(record)?.label}</strong>
    </Link>
  );
}
