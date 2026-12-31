import { useEffect, useRef } from "react";

/** Both the accelerator and its displayed name come from the same binding. */
export function useCommandShortcut(name: string, key: string) {
  const trigger = useRef<HTMLButtonElement>(null);
  const mac = /Mac|iPhone|iPad/.test(navigator.platform);
  const label = `${name} (${mac ? "Option" : "Alt"}+Shift+${key})`;
  useEffect(() => {
    const activate = (event: KeyboardEvent) => {
      if (
        event.altKey &&
        event.shiftKey &&
        !event.ctrlKey &&
        !event.metaKey &&
        event.code === `Key${key}` &&
        !event.repeat &&
        !document.querySelector('[aria-modal="true"]')
      ) {
        event.preventDefault();
        trigger.current?.click();
      }
    };
    window.addEventListener("keydown", activate);
    return () => window.removeEventListener("keydown", activate);
  }, [key]);
  return { trigger, label };
}
