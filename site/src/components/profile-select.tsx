import { Divider, Field, Select } from "@fluentui/react-components";
import type { JSX } from "react";
import { useRecordStyles } from "@/styles/records";

interface ProfileSelectProps {
  /** Every profile the selected project publishes under, sorted. */
  profiles: string[];
  value: string | null;
  onChange: (profile: string | null) => void;
}

/**
 * Which build profile the project is read at.
 *
 * A project can publish the same commit under several profiles — molrs ships
 * benchmarks for linux-x86_64 and macos-aarch64 — and a history series has to
 * stay inside one of them or it plots two machines as one trend. Without this
 * control the other profile is simply unreachable.
 *
 * An explicit profile remains visible so a shared link can return to latest per record.
 */
export function ProfileSelect({
  profiles,
  value,
  onChange,
}: ProfileSelectProps): JSX.Element | null {
  const styles = useRecordStyles();
  if (profiles.length === 0 || (profiles.length === 1 && !value)) return null;

  return (
    <>
      <Field className={styles.field} label="Build profile" orientation="horizontal" size="small">
        <Select
          appearance="underline"
          size="small"
          value={value ?? ""}
          onChange={(event) => onChange(event.target.value || null)}
        >
          <option value="">Latest per record</option>
          {profiles.map((profile) => (
            <option key={profile} value={profile}>
              {profile}
            </option>
          ))}
        </Select>
      </Field>
      <Divider vertical aria-hidden="true" className={styles.commandDivider} />
    </>
  );
}
