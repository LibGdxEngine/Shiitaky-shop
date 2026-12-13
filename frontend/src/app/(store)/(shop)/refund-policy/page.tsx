import type { Metadata } from "next";
import { PolicyPage } from "@/features/shiitakee/policy/PolicyPage";
import { policy } from "@/features/shiitakee/policy/policies";
import { pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

export const revalidate = 3600;

const HREF = "/refund-policy";
const DESCRIPTION = "شروط استرجاع واستبدال المنتجات واسترداد المبلغ في متجر شيتاكي: 14 يوماً من تاريخ الاستلام.";

export const metadata: Metadata = pageMetadata({ title: policy(HREF).title, description: DESCRIPTION, path: HREF });

/** Return, exchange and refund terms. */
export default async function RefundPolicyPage() {
  const settings = await storefrontApi.settings();
  return (
    <PolicyPage
      href={HREF}
      lead="يمكنك استرجاع طلبك خلال 14 يوماً من تاريخ الاستلام وفق الشروط التالية."
      whatsapp={settings.whatsapp_number ?? ""}
      english={
        <>
          <h3>Returns within 14 days</h3>
          <p>
            You may return a product within 14 days of the delivery date, provided it is unused, sealed and in its
            original packaging, in the condition you received it.
          </p>
          <h3>Defective, damaged or wrong items</h3>
          <p>
            If a product arrives defective, damaged or different from what you ordered, contact us within 30 days of
            delivery. We will replace it or refund the full amount, and we bear all shipping costs.
          </p>
          <h3>Items that cannot be returned</h3>
          <p>
            For health and safety reasons, food products, supplements, herbs and oils cannot be returned once they have
            been opened or used, unless they are defective.
          </p>
          <h3>Return shipping</h3>
          <ul>
            <li>Defective, damaged or wrong item: return shipping is on us.</li>
            <li>Change of mind: the customer pays the return shipping, and the original shipping fee is not refunded.</li>
          </ul>
          <h3>How to request a return</h3>
          <ol>
            <li>Contact us by WhatsApp or phone with your order number and the reason for the return.</li>
            <li>For a defective or damaged product, send us a clear photo of it.</li>
            <li>We arrange with you how the product will be collected or sent back.</li>
          </ol>
          <h3>Refunds</h3>
          <p>
            Once we receive and check the returned product, we refund the amount within 14 days, by mobile wallet or bank
            transfer as agreed with you. You may choose a replacement product instead of a refund.
          </p>
          <h3>Refusing an order on delivery</h3>
          <p>You may check the parcel with the courier and refuse it if it is damaged or does not match your order.</p>
        </>
      }
    >
      <h2>الاسترجاع خلال 14 يوماً</h2>
      <p>
        يحق لك استرجاع المنتج خلال 14 يوماً من تاريخ الاستلام، بشرط أن يكون غير مستخدم ومغلقاً في عبوته الأصلية وبالحالة
        التي استلمته عليها.
      </p>
      <h2>المنتج المعيب أو التالف أو الخاطئ</h2>
      <p>
        إذا وصلك منتج معيب أو تالف أو مختلف عمّا طلبته، تواصل معنا خلال 30 يوماً من تاريخ الاستلام، ونستبدله أو نرد لك
        المبلغ كاملاً ونتحمل جميع مصاريف الشحن.
      </p>
      <h2>منتجات لا يمكن استرجاعها</h2>
      <p>
        حفاظاً على الصحة والسلامة، لا يمكن استرجاع المنتجات الغذائية والمكملات والأعشاب والزيوت بعد فتحها أو استخدامها،
        إلا إذا كان بها عيب.
      </p>
      <h2>مصاريف شحن الاسترجاع</h2>
      <ul>
        <li>منتج معيب أو تالف أو خاطئ: نتحمل نحن مصاريف شحن الاسترجاع.</li>
        <li>تغيير الرأي: يتحمل العميل مصاريف شحن الاسترجاع، ولا تُرد مصاريف الشحن الأصلية.</li>
      </ul>
      <h2>طريقة طلب الاسترجاع</h2>
      <ol>
        <li>تواصل معنا عبر واتساب أو الهاتف واذكر رقم الطلب وسبب الاسترجاع.</li>
        <li>في حالة المنتج المعيب أو التالف، أرسل لنا صورة واضحة له.</li>
        <li>ننسّق معك طريقة استلام المنتج أو إرساله إلينا.</li>
      </ol>
      <h2>استرداد المبلغ</h2>
      <p>
        بعد استلام المنتج المرتجع وفحصه، نرد لك المبلغ خلال 14 يوماً عبر محفظة إلكترونية أو تحويل بنكي حسب الاتفاق معك.
        ويمكنك اختيار منتج بديل بدلاً من استرداد المبلغ.
      </p>
      <h2>رفض الطلب عند الاستلام</h2>
      <p>يمكنك فحص الشحنة مع المندوب ورفض استلامها إذا كانت تالفة أو غير مطابقة لطلبك.</p>
    </PolicyPage>
  );
}
