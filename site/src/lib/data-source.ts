declare const MOLCI_DATA_BASE: string;

export function dataUrl(relativePath: string) {
  return `${MOLCI_DATA_BASE}/${relativePath}`;
}
