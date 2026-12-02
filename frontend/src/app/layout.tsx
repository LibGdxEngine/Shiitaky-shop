/**
 * The shared root layout stays minimal: fonts, CSS and providers belong to the route groups.
 * `(app)` carries the dashboard styles and the NextAuth SessionProvider; `(store)` carries the
 * storefront styles and no session provider, so guests never call /api/auth/session.
 */
export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ar" dir="rtl" className="h-full antialiased">
      <body>{children}</body>
    </html>
  );
}
