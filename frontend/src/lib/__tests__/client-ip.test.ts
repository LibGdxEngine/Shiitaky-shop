import { expect, it } from "vitest";
import { clientIpFrom } from "../client-ip";

it.each([
  ["client, proxy", 1, "proxy"],
  ["client, edge", 2, "client"],
  ["spoofed, client, edge", 2, "client"],
  ["only", 2, "only"],
  [" a ,  b ", 1, "b"],
  ["", 1, undefined],
  [null, 1, undefined],
])("picks the client from %j with %i proxies", (xff, proxies, expected) => {
  expect(clientIpFrom(xff, proxies)).toBe(expected);
});
