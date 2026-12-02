import "server-only";

import type { components } from "./generated";
import { createRequestServerApiClient, createServerApiClient } from "./server";

type Schemas = components["schemas"];

/** Shopper calls made by the Next server itself (NextAuth callbacks), never from a browser. */
export const storeServerApi = {
  /** Email login. The client IP is forwarded so Django throttles the visitor, not this server. */
  login: (body: Schemas["StoreLoginRequest"], clientIp?: string) =>
    createRequestServerApiClient(clientIp).post<Schemas["StoreTokens"]>("/product/store/account/login/", body, {
      auth: false,
    }),
  /** Full search results for /search, throttled per visitor like the browser's live search. */
  search: (query: { q: string; page: number; page_size: number }, clientIp?: string) =>
    createRequestServerApiClient(clientIp).get<Schemas["PaginatedProductCardList"]>("/product/store/products/", {
      auth: false,
      query,
    }),
  profile: (accessToken: string) =>
    createServerApiClient(accessToken).get<Schemas["Profile"]>("/product/store/account/profile/"),
};
