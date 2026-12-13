import type { Metadata } from "next";
import { fmt, price } from "@/features/shiitakee/format";
import { PolicyPage } from "@/features/shiitakee/policy/PolicyPage";
import { policy } from "@/features/shiitakee/policy/policies";
import { pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

export const revalidate = 3600;

const HREF = "/shipping-policy";
const DESCRIPTION = "مناطق التوصيل، مدة الشحن، مصاريف الشحن والدفع عند الاستلام في متجر شيتاكي.";

export const metadata: Metadata = pageMetadata({ title: policy(HREF).title, description: DESCRIPTION, path: HREF });

/** Delivery areas, times and fees. The free-shipping line follows Store settings (ISR, tag `catalog`). */
export default async function ShippingPolicyPage() {
  const settings = await storefrontApi.settings();
  const threshold = price(settings.free_shipping_threshold ?? "");
  return (
    <PolicyPage
      href={HREF}
      lead="كل ما تحتاج معرفته عن توصيل طلبك: المناطق، المدة والمصاريف."
      whatsapp={settings.whatsapp_number ?? ""}
      english={
        <>
          <h3>Delivery areas</h3>
          <p>We deliver to all governorates of Egypt, to the address you enter at checkout.</p>
          <h3>Order confirmation and processing</h3>
          <p>
            After you place an order we confirm it with you by WhatsApp or phone. Confirmed orders are prepared and handed
            to the courier within 1–2 business days.
          </p>
          <h3>Delivery time</h3>
          <ul>
            <li>Cairo and Giza: 1–3 business days.</li>
            <li>All other governorates: 3–7 business days.</li>
          </ul>
          <p>
            Delivery may take longer during public holidays, sales seasons or circumstances beyond our control. We will
            let you know if your order is delayed.
          </p>
          <h3>Shipping fees</h3>
          <p>
            The shipping fee depends on your city. It is shown in the cart and at checkout before you confirm the order,
            and it is added to the order total.
          </p>
          {threshold > 0 ? <p>Shipping is free for orders of EGP {fmt(threshold)} or more.</p> : null}
          <h3>Payment</h3>
          <p>Payment is cash on delivery: you pay the courier the order total, including the shipping fee, when you receive it.</p>
          <h3>Receiving your order</h3>
          <p>
            The courier calls you before delivery. Please check the parcel when you receive it. If it arrives damaged or
            does not match your order, tell us straight away so we can fix it under our refund and return policy.
          </p>
          <p>
            If the courier cannot reach you, we will contact you to arrange another delivery attempt. An order that cannot
            be delivered after repeated attempts may be cancelled.
          </p>
        </>
      }
    >
      <h2>مناطق التوصيل</h2>
      <p>نوصّل لجميع محافظات جمهورية مصر العربية، إلى العنوان الذي تكتبه عند إتمام الطلب.</p>
      <h2>تأكيد الطلب وتجهيزه</h2>
      <p>بعد إرسال الطلب نؤكده معك عبر واتساب أو الهاتف. يُجهَّز الطلب المؤكد ويُسلَّم لشركة الشحن خلال يوم إلى يومي عمل.</p>
      <h2>مدة التوصيل</h2>
      <ul>
        <li>القاهرة والجيزة: من 1 إلى 3 أيام عمل.</li>
        <li>باقي المحافظات: من 3 إلى 7 أيام عمل.</li>
      </ul>
      <p>قد تزيد المدة في الإجازات الرسمية ومواسم العروض أو لظروف خارجة عن إرادتنا، وسنبلغك إذا تأخر طلبك.</p>
      <h2>مصاريف الشحن</h2>
      <p>تختلف مصاريف الشحن حسب المدينة، وتظهر لك في السلة وفي صفحة إتمام الطلب قبل التأكيد، وتُضاف إلى إجمالي الطلب.</p>
      {threshold > 0 ? <p>الشحن مجاني للطلبات من {fmt(threshold)} ج.م فأكثر.</p> : null}
      <h2>الدفع</h2>
      <p>الدفع عند الاستلام: تدفع لمندوب الشحن إجمالي الطلب شاملاً مصاريف الشحن عند استلامه.</p>
      <h2>استلام الطلب</h2>
      <p>
        يتصل بك المندوب قبل التوصيل. نرجو فحص الشحنة عند الاستلام، وإذا وصلت تالفة أو غير مطابقة لطلبك فأبلغنا فوراً لنحل
        المشكلة وفق سياسة الاسترجاع والاستبدال.
      </p>
      <p>إذا تعذّر على المندوب الوصول إليك نتواصل معك لتحديد موعد آخر. وقد يُلغى الطلب إذا تعذّر تسليمه بعد محاولات متكررة.</p>
    </PolicyPage>
  );
}
