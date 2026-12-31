import { isIPv6 } from "node:net";

export const host = process.env.MOLCI_SITE_HOST ?? "127.0.0.1";
export const port = Number(process.env.MOLCI_SITE_PORT ?? 4174);
if (!Number.isInteger(port) || port < 1 || port > 65535)
  throw new Error("MOLCI_SITE_PORT must be a TCP port from 1 to 65535");
export const baseURL = `http://${isIPv6(host) ? `[${host}]` : host}:${port}`;
