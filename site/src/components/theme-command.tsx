import {
  Button,
  Menu,
  MenuItemRadio,
  MenuList,
  MenuPopover,
  MenuTrigger,
  Tooltip,
} from "@fluentui/react-components";
import { DarkThemeRegular } from "@fluentui/react-icons";
import type { ThemeChoice } from "@/lib/theme-preference";
import { useCommandShortcut } from "./command-shortcut";
export function ThemeCommand({
  choice,
  onChange,
}: {
  choice: ThemeChoice;
  onChange: (choice: ThemeChoice) => void;
}) {
  const { trigger, label } = useCommandShortcut("Theme", "T");
  return (
    <Menu checkedValues={{ theme: [choice] }}>
      <MenuTrigger>
        <Tooltip content={label} relationship="description">
          <Button
            ref={trigger}
            appearance="subtle"
            size="small"
            icon={<DarkThemeRegular />}
            aria-label={label}
          />
        </Tooltip>
      </MenuTrigger>
      <MenuPopover>
        <MenuList>
          {(["System", "Light", "Dark"] as const).map((mode) => {
            const value = mode.toLowerCase() as ThemeChoice;
            return (
              <MenuItemRadio name="theme" value={value} key={value} onClick={() => onChange(value)}>
                {mode}
              </MenuItemRadio>
            );
          })}
        </MenuList>
      </MenuPopover>
    </Menu>
  );
}
