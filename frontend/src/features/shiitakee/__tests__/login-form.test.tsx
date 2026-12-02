// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { signIn } from "next-auth/react";
import { LoginForm } from "../auth/LoginForm";
import { afterSignIn } from "../account/session";
import { socialLinkApi } from "@/lib/api/store";

const push = vi.fn();
vi.mock("next-auth/react", () => ({ signIn: vi.fn(), getSession: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, replace: vi.fn(), refresh: vi.fn() }) }));
vi.mock("../account/session", () => ({ afterSignIn: vi.fn(async () => undefined) }));
vi.mock("@/lib/api/store", () => ({ socialLinkApi: { request: vi.fn(), confirm: vi.fn() } }));
afterEach(cleanup);

function fill(email: string, password: string) {
  fireEvent.change(screen.getByLabelText("الإيميل"), { target: { value: email } });
  fireEvent.change(screen.getByLabelText("كلمة السر"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "دخول" }));
}

it("signs in by email with store-credentials, sets the hint and goes to the welcome step", async () => {
  vi.mocked(signIn).mockResolvedValue({ ok: true, error: null, status: 200, url: null });
  render(<LoginForm googleEnabled={false} callbackUrl="/checkout" />);
  fill("a@example.com", "secret-pass1");
  await waitFor(() => expect(push).toHaveBeenCalledWith("/account/welcome?callbackUrl=%2Fcheckout"));
  expect(signIn).toHaveBeenCalledWith("store-credentials", { redirect: false, email: "a@example.com", password: "secret-pass1" });
  expect(afterSignIn).toHaveBeenCalled();
});

it("shows the Arabic message for wrong credentials and stays on the page", async () => {
  vi.mocked(signIn).mockResolvedValue({ ok: false, error: "INVALID_CREDENTIALS", status: 401, url: null });
  render(<LoginForm googleEnabled={false} callbackUrl="/" />);
  fill("a@example.com", "wrong-pass1");
  await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("الإيميل أو كلمة السر غير صحيحة"));
  expect(push).not.toHaveBeenCalled();
});

it("validates before calling NextAuth", () => {
  render(<LoginForm googleEnabled={false} callbackUrl="/" />);
  fill("not-an-email", "");
  expect(signIn).not.toHaveBeenCalled();
  expect(screen.getByText("اكتب إيميل صحيح")).toBeDefined();
  expect(screen.getByText("اكتب كلمة السر")).toBeDefined();
});

it("shows Google only when configured, sending it through the welcome step", () => {
  const { rerender } = render(<LoginForm googleEnabled={false} callbackUrl="/" />);
  expect(screen.queryByRole("button", { name: "الدخول بجوجل" })).toBeNull();
  rerender(<LoginForm googleEnabled callbackUrl="/" />);
  fireEvent.click(screen.getByRole("button", { name: "الدخول بجوجل" }));
  expect(signIn).toHaveBeenCalledWith("google", { callbackUrl: "/account/welcome?callbackUrl=%2F" });
});

it("explains a refused Google link and runs the email-code link flow from the ticket", async () => {
  vi.mocked(socialLinkApi.request).mockResolvedValue({ message: "ok" });
  vi.mocked(socialLinkApi.confirm).mockResolvedValue({ message: "ok" });
  vi.mocked(signIn).mockResolvedValue(undefined as never);
  render(<LoginForm googleEnabled callbackUrl="/" error="LINK_REQUIRES_PASSWORD" ticket="tick.et" />);
  expect(screen.getByText(/الإيميل ده مسجل عندنا بباسورد/)).toBeDefined();
  expect(screen.getByRole("link", { name: "نسيت كلمة السر" }).getAttribute("href")).toBe("/forgot-password");

  fireEvent.click(screen.getByRole("button", { name: "ابعتلي كود على الإيميل" }));
  await waitFor(() => expect(socialLinkApi.request).toHaveBeenCalledWith("tick.et"));
  fireEvent.change(await screen.findByLabelText("الكود"), { target: { value: "123456" } });
  fireEvent.click(screen.getByRole("button", { name: "ده حسابي، اربط جوجل" }));
  await waitFor(() =>
    expect(socialLinkApi.confirm).toHaveBeenCalledWith({ ticket: "tick.et", code: "123456", mode: "link" }),
  );
  expect(signIn).toHaveBeenCalledWith("google", { callbackUrl: "/account/welcome?callbackUrl=%2F" });
});

it("offers reclaim with the same code", async () => {
  vi.mocked(socialLinkApi.request).mockResolvedValue({ message: "ok" });
  vi.mocked(socialLinkApi.confirm).mockRejectedValue(new Error("bad"));
  render(<LoginForm googleEnabled callbackUrl="/" error="LINK_REQUIRES_PASSWORD" ticket="t" />);
  fireEvent.click(screen.getByRole("button", { name: "ابعتلي كود على الإيميل" }));
  fireEvent.change(await screen.findByLabelText("الكود"), { target: { value: "654321" } });
  fireEvent.click(screen.getByRole("button", { name: "ماعملتش الحساب ده، استرجعه" }));
  await waitFor(() => expect(screen.getByText("الكود غير صحيح أو انتهت صلاحيته.")).toBeDefined());
  expect(socialLinkApi.confirm).toHaveBeenCalledWith({ ticket: "t", code: "654321", mode: "reclaim" });
});
