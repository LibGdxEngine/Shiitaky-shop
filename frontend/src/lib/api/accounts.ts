"use client";

import type { components } from "./generated";
import { apiClient } from "./browser";

type Schemas = components["schemas"];

/** Public (unauthenticated) account flow: password recovery by emailed code. */
export const accountsApi = {
  forgotPassword: (body: Schemas["PasswordForgotRequest"]) =>
    apiClient.post<Schemas["PasswordForgotResponse"]>("/v1/auth/password/forgot/", body, { auth: false }),
  verifyPasswordReset: (body: Schemas["PasswordResetVerifyRequest"]) =>
    apiClient.post<Schemas["PasswordResetVerified"]>("/v1/auth/password/reset/verify/", body, { auth: false }),
  resendPasswordReset: (body: Schemas["PasswordResetResendRequest"]) =>
    apiClient.post<Schemas["VerificationResent"]>("/v1/auth/password/reset/resend/", body, { auth: false }),
  resetPassword: (body: Schemas["PasswordResetConfirmRequest"]) =>
    apiClient.post<unknown>("/v1/auth/password/reset/", body, { auth: false }),
};
