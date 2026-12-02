# Storefront manual checklist

Run against `next start` (or `npm run dev`) plus Django, with seeded products and countries. Agents and humans follow the same script; record pass/fail with a screenshot per flow in the PR. API paths below are relative to `/api` (the browser calls them through the gateway). Playwright is a follow-up, not a dependency.

Conventions: "none" means no request of that kind may appear in the network panel. Arabic text is quoted exactly as rendered.

## 1. Search to product
1. Open `/`. Network: `GET /api/auth/session` none for a guest.
2. Type "عسل" in the navbar search (placeholder "ابحث عن عسل، ماتشا، مكملات…"). Expect `GET /product/store/products/search/?q=…` 200 and a result list ("نتائج البحث") with `N نتيجة` announced.
3. Press Enter on "كل النتائج لـ «عسل»". Expect `/search?q=…` with heading "نتائج البحث عن «عسل»" and "N نتيجة".
4. Open a product card. Expect `/products/<slug>`, `GET /product/store/products/<slug>/` served from cache (no client call), and the buy box with "أضف للسلة".
5. Search "x" (1 char): "اكتب حرفين على الأقل عشان نبدأ البحث."; search a nonsense word: "لا توجد نتائج لـ «…»".

## 2. Add to cart
1. On a product page click "أضف للسلة". Expect the button to show "في السلة" and the cart badge to increment. Network: no order or account call.
2. Reload: the cart persists (local storage).
3. Open `/cart`. Expect the line, quantity controls and "إتمام الطلب" / "كمّل تسوّق". An empty cart shows "السلة فاضية." and "تسوّق المنتجات".

## 3. Cart quote refresh
1. With items in `/cart`, expect `POST /product/store/cart/quote/` 200 on mount, then again about 250 ms after each quantity change (debounced to one call).
2. In the admin change the product price, wait for revalidation, then change the quantity: the line shows the new price flagged as changed and the total comes from the quote.
3. Deactivate the product in the admin and quote again: the line is marked unavailable, "احذف المنتجات غير المتاحة عشان تكمل الطلب." appears and "إتمام الطلب" is disabled.
4. Stop Django and change a quantity: the quote state shows an error and the last total stays; no crash.

## 4. Checkout to order and WhatsApp hand-off
1. From `/cart` click "إتمام الطلب" to `/checkout`. Network: `GET /product/store/countries/` 200.
2. Submit empty: "اكتب الاسم بالكامل", "اختار الدولة", "اختار المدينة", "اكتب العنوان بالتفصيل (الشارع، رقم العمارة، علامة مميزة)" and no order request.
3. Fill name, mobile, country, city, address, notes and click "تأكيد الطلب وإرساله على واتساب" (label becomes "بنسجّل الطلب…"). Expect exactly one `POST /product/store/orders/` 201 with an `idempotency_key`, no prices in the body, then `/checkout/success?ref=SK-XXXXXX`.
4. The success page shows "اتسجل طلبك", "رقم الطلب: SK-XXXXXX", "N منتج · الإجمالي … ج.م · الدفع عند الاستلام" and the tab navigates once to the server-built `https://wa.me/<number>?text=…` (message in Arabic, URL at most 2000 characters, no shiitakee.com links).
5. Press Back: the page shows the reference and "ابعت الطلب على واتساب" (no second automatic navigation). The cart is empty.
6. Offline submit: "مقدرناش نوصل للسيرفر. اتأكد من الإنترنت ودوس «تأكيد الطلب» تاني، مش هيتكرر الطلب." Retrying creates one order only.

## 5. Idempotency-conflict screen
1. Place an order, then in dev tools resend `POST /product/store/orders/` with the same `idempotency_key` and the same body: 200 with the same reference.
2. Resend with the same key and a changed cart or address: 409 `idempotency_conflict` with `context.reference`.
3. In the UI (change the cart in a second tab after submitting from the first and retry): the checkout panel shows "الطلب ده اتسجل قبل كده", "السلة اتغيرت بعد ما بعتّ الطلب.", "رقم الطلب المسجّل: SK-…", a link "عرض الطلب المسجّل" to `/checkout/success?ref=…` and a "طلب جديد" button. No automatic resubmit; only "طلب جديد" generates a new key.

## 6. Signup with all fields
1. Open `/signup`. Submit empty: "اكتب الاسم الأول", "اكتب اسم العائلة", "اكتب إيميل صحيح", password rule message, "اختار الدولة", "اختار المدينة", "اكتب العنوان بالتفصيل".
2. Fill first and last name, email, password (8+ chars with a letter and a digit; hint shows "ضعيفة…", "كويسة" or "قوية"), mobile, country, city, address and click "إنشاء الحساب" ("بننشئ حسابك…").
3. Network: `POST /product/store/account/register/` 201, `POST /api/auth/callback/store-credentials` (NextAuth), then `/account/welcome` ("أهلاً بيك! بنجهّز حسابك…") and `GET /product/store/account/profile/` 200, landing on the callback URL.
4. Repeat with the same email: "تعذر إنشاء الحساب بالبيانات دي — جرّب تسجيل الدخول أو استرجاع كلمة السر" style failure, never "email exists".

## 7. Email login
1. Sign out, open `/login` ("تسجيل الدخول"). Submit empty: "اكتب إيميل صحيح", "اكتب كلمة السر".
2. Wrong password: `POST /product/store/account/login/` 400 shown as "الإيميل أو كلمة السر غير صحيحة." Right password ("دخول", "بندخّلك…"): redirect through `/account/welcome` to the callback or `/account`.
3. A mobile number in the email field never signs in.
4. `/dashboard` still works for an existing dashboard user.

## 8. Google link-required notice
Needs the Google OAuth client; otherwise rely on the backend tests.
1. Register by email and password, skip verification, sign out, click "الدخول بجوجل" with the same email.
2. Expect `/login?error=LINK_REQUIRES_PASSWORD&ticket=…` with "الإيميل ده مسجل عندنا بباسورد. ادخل بالباسورد أو استرجعه بالإيميل، وبعدها تقدر تربط جوجل.", plus links "الدخول بكلمة السر" and "نسيت كلمة السر".
3. "ابعتلي كود على الإيميل" requests a code; enter it and choose "ده حسابي، اربط جوجل" (then `signIn("google")`, "تمام، بنكمّل الدخول بجوجل…") or "ماعملتش الحساب ده، استرجعه" (note: «استرجاع» بيلغي كلمة السر القديمة وبيمسح بيانات التوصيل اللي على الحساب.). A bad code shows "الكود غير صحيح أو انتهت صلاحيته."
4. Any other `?error=` shows "مقدرناش نكمّل الدخول. جرّب تاني."

## 9. Forgot password
1. From `/login` click "نسيت كلمة السر؟" to `/forgot-password`. Submit an empty email: "اكتب الإيميل اللي سجلت بيه".
2. "ابعت الكود": `POST /v1/auth/password/forgot/` 200 with the same neutral reply for known and unknown emails: "لو <email> له حساب عندنا، بعتنا له كود. اكتبه هنا."
3. Enter the code, "تأكيد الكود": `POST /v1/auth/password/reset/verify/`. Wrong code: "الكود غير صحيح أو انتهت صلاحيته." "ابعت الكود تاني" calls `/v1/auth/password/reset/resend/`.
4. New password under the rule: "كلمة السر لازم تكون 8 حروف على الأقل وفيها حرف ورقم". Valid: "احفظ كلمة السر وادخل" calls `POST /v1/auth/password/reset/`, signs in and lands on `/account/welcome?callbackUrl=%2Faccount`. The old password no longer works.

## 10. Account and orders
1. Signed in, open `/account`: profile form (first and last name, mobile, country, city, address) loads from `GET /product/store/account/profile/`. If the email is unverified a banner "أكد إيميلك" appears: "ابعتلي كود", enter 6 digits, banner disappears.
2. Edit and save: `PUT /product/store/account/profile/` 200.
3. Open `/account/orders` ("طلباتي"): `GET /product/store/account/orders/` lists orders newest first with a status pill (جديد, اتأكد, اتشحن, اتسلّم, ملغي), "N منتج" and the total. An empty account shows "لسه معملتش طلبات."
4. Open an order: `GET /product/store/account/orders/<reference>/` shows "طلب SK-…", items, "المجموع", "الشحن", "الإجمالي", "التوصيل". Another user's reference shows "الطلب ده مش موجود في حسابك." (404).
5. Signed-in checkout stores the user on the order and offers "احفظ البيانات دي في حسابي"; a guest sees "عندك حساب؟ سجّل دخول".

## 11. Wishlist merge on sign-in
1. As a guest tap the heart on two products. Network: no `/account/wishlist` call; ids live in local storage. `/wishlist` lists them.
2. Sign in. On `/account/welcome` expect one `POST /product/store/account/wishlist/merge/` with `product_ids`, then the profile call, and the saved list includes both products.
3. Toggle a heart while signed in: `PUT` or `DELETE /product/store/account/wishlist/<product_id>/`; on failure the local toggle is undone.
4. `/wishlist` shows "أضف الكل للسلة (N)", "انقل للسلة", "احذف" and "شارك المفضلة"; empty: "لسه مفيش منتجات في المفضلة. دوس على القلب في أي منتج عشان تحفظه هنا."

## 12. Blog list and post
1. Open `/blog`: heading "المدونة", "نصايح ومعلومات عن الصحة من الطبيعة.", published posts with "N دقايق قراءة". No posts: "لسه مفيش مقالات منشورة."
2. Open a post: cover and body render, the `PostImage` gallery shows under the body, related-product links stay in-site (no shiitakee.com, no external shop links).
3. A draft post's URL returns 404.

## 13. Reviews
1. On a product page "اكتب تقييمك": submit with no stars: "اختار عدد النجوم"; short body: "اكتب 10 حروف على الأقل"; guest without name: "اكتب اسمك".
2. Valid submit: `POST /product/store/products/<slug>/reviews/` 201 and "شكراً لتقييمك! تقييمك هيظهر بعد المراجعة". The review is not listed until approved in the admin.

## 14. Admin changes appear after revalidation
Needs `REVALIDATE_SECRET` set on both sides.
1. In Django admin create a category, then a product in it (price, image, active). Network on the Django side: a `revalidate_frontend` task posting `POST /api/revalidate` with `x-revalidate-secret` (200). A wrong secret returns 401.
2. Reload `/shop`, the category page and `/` within seconds: the new category and product appear without a rebuild; the product page `/products/<slug>` resolves and is in `/sitemap.xml`.
3. Edit the product price: the card and the product page show the new price after revalidation.
4. Publish a blog post: it appears on `/blog` and `/`; unpublish it: `/blog/<slug>` returns 404 and the list drops it.
5. Backend logs show `revalidate.sent` (tags, status) for each save; none contains customer data.

## Global checks
- `grep -rn "shiitakee.com"` over `frontend/.next/server`, `frontend/.next/static` and the JSON of `home/`, `products/`, `products/<slug>/` and `search/` returns 0.
- No request carries a client-computed price; totals always come from the quote or the saved order.
- Logs for order creation, login failure, review submission and revalidation hold ids and codes only: no phone, email or address.
