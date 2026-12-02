"use client";

import type { components } from "./generated";
import { apiClient } from "./browser";
import { createApiClient } from "./client";
import { hasAccountHint } from "@/lib/account-hint";

type Schemas = components["schemas"];

/**
 * Public store calls attach a token only when the account hint is set. Without it the client
 * never asks NextAuth for a session, so guests make no `/api/auth/session` request.
 */
const optionalAuth = () => (hasAccountHint() ? undefined : false);

const product = (slug: string) => `/product/store/products/${encodeURIComponent(slug)}`;
const ACCOUNT = "/product/store/account";

export type ProductListQuery = {
  category?: string;
  ids?: string;
  q?: string;
  on_sale?: boolean;
  ordering?: string;
  page?: number;
  page_size?: number;
};

export const storeApi = {
  search: (q: string, limit = 8, signal?: AbortSignal) =>
    apiClient.get<Schemas["SearchResponse"]>("/product/store/products/search/", {
      auth: false,
      query: { q, limit },
      signal,
    }),
  listProducts: (query: ProductListQuery) =>
    apiClient.get<Schemas["PaginatedProductCardList"]>("/product/store/products/", { auth: false, query }),
  quote: (body: Schemas["QuoteRequestRequest"]) =>
    apiClient.post<Schemas["QuoteResponse"]>("/product/store/cart/quote/", body, { auth: false }),
  createOrder: (body: Schemas["OrderCreateRequest"]) =>
    apiClient.post<Schemas["OrderCreated"]>("/product/store/orders/", body, { auth: optionalAuth() }),
  listReviews: (slug: string, query: { page?: number; ordering?: "-created_at" | "-rating" } = {}) =>
    apiClient.get<Schemas["PaginatedReviewList"]>(`${product(slug)}/reviews/`, { auth: false, query }),
  createReview: (slug: string, body: Schemas["ReviewCreateRequest"]) =>
    apiClient.post<Schemas["ReviewCreated"]>(`${product(slug)}/reviews/`, body, { auth: optionalAuth() }),
};

/** Same-origin routes served by Next itself, not Django. */
const siteClient = createApiClient({ baseUrl: "" });

/** The landing page's shop tabs after the first, keyed by tab (`app/(store)/(shop)/shop-tabs`). */
export const shopTabsApi = {
  laterTabs: () => siteClient.get<Record<string, Schemas["ProductCard"][]>>("/shop-tabs", { auth: false }),
};

/** Signed-in shopper endpoints (`allow_customer_scope` on the Django side). */
export const storeAccountApi = {
  register: (body: Schemas["StoreRegisterRequest"]) =>
    apiClient.post<Schemas["StoreTokens"]>(`${ACCOUNT}/register/`, body, { auth: false }),
  profile: () => apiClient.get<Schemas["Profile"]>(`${ACCOUNT}/profile/`),
  updateProfile: (body: Schemas["ProfileUpdateRequest"]) =>
    apiClient.put<Schemas["Profile"]>(`${ACCOUNT}/profile/`, body),
  orders: (page = 1) =>
    apiClient.get<Schemas["PaginatedAccountOrderSummaryList"]>(`${ACCOUNT}/orders/`, { query: { page } }),
  order: (reference: string) =>
    apiClient.get<Schemas["AccountOrderDetail"]>(`${ACCOUNT}/orders/${encodeURIComponent(reference)}/`),
  wishlist: () => apiClient.get<Schemas["Wishlist"]>(`${ACCOUNT}/wishlist/`),
  mergeWishlist: (productIds: string[]) =>
    apiClient.post<Schemas["Wishlist"]>(`${ACCOUNT}/wishlist/merge/`, { product_ids: productIds }),
  addToWishlist: (productId: string) => apiClient.put<unknown>(`${ACCOUNT}/wishlist/${productId}/`),
  removeFromWishlist: (productId: string) => apiClient.delete<unknown>(`${ACCOUNT}/wishlist/${productId}/`),
  requestEmailVerification: () =>
    apiClient.post<Schemas["EmailVerifyRequested"]>("/v1/auth/email/verify/request/"),
  confirmEmailVerification: (code: string) =>
    apiClient.post<Schemas["MessageResponse"]>("/v1/auth/email/verify/confirm/", { code }),
};

/** The Google link ticket flow from the `/login?error=LINK_REQUIRES_PASSWORD` notice (no session). */
export const socialLinkApi = {
  request: (ticket: string) =>
    apiClient.post<Schemas["MessageResponse"]>("/v1/auth/social/link/request/", { ticket }, { auth: false }),
  confirm: (body: Schemas["SocialLinkConfirmRequest"]) =>
    apiClient.post<Schemas["MessageResponse"]>("/v1/auth/social/link/confirm/", body, { auth: false }),
};
