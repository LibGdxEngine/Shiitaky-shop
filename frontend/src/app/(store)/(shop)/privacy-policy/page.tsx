import type { Metadata } from "next";
import { PolicyPage } from "@/features/shiitakee/policy/PolicyPage";
import { policy } from "@/features/shiitakee/policy/policies";
import { pageMetadata } from "@/features/shiitakee/seo";
import { storefrontApi } from "@/lib/api/storefront";

export const revalidate = 3600;

const HREF = "/privacy-policy";
const DESCRIPTION = "كيف يجمع متجر شيتاكي بياناتك الشخصية ويستخدمها ويحميها، وما هي حقوقك عليها.";

export const metadata: Metadata = pageMetadata({ title: policy(HREF).title, description: DESCRIPTION, path: HREF });

/** What the store collects and why. Keep it in step with what checkout, accounts and reviews really store. */
export default async function PrivacyPolicyPage() {
  const settings = await storefrontApi.settings();
  return (
    <PolicyPage
      href={HREF}
      lead="نحترم خصوصيتك، ونوضح هنا ما نجمعه من بيانات ولماذا."
      whatsapp={settings.whatsapp_number ?? ""}
      english={
        <>
          <p>
            This policy explains what personal data Shiitake collects when you use this website, how we use it and the
            choices you have.
          </p>
          <h3>Data we collect</h3>
          <ul>
            <li>
              <strong>Order details:</strong> your name, mobile number, country, city, delivery address, any notes you
              add, and the products you order.
            </li>
            <li>
              <strong>Account details</strong> (if you create an account): your name, email address and password, stored
              in protected form, or your name and email from Google if you sign in with Google, together with your saved
              address, order history and wishlist.
            </li>
            <li>
              <strong>Reviews:</strong> the name, rating and text you submit with a product review.
            </li>
            <li>
              <strong>Technical data:</strong> a one-way hashed form of your IP address, kept with orders and reviews to
              prevent abuse, and standard server logs.
            </li>
          </ul>
          <h3>How we use your data</h3>
          <ul>
            <li>To confirm, prepare and deliver your orders, and to contact you about them by phone or WhatsApp.</li>
            <li>To run your account and show you your orders and wishlist.</li>
            <li>To answer your questions and handle returns and complaints.</li>
            <li>To protect the website from fraud and misuse, and to improve our products and service.</li>
          </ul>
          <h3>Payment</h3>
          <p>Payment is cash on delivery. We do not collect or store any bank card details on this website.</p>
          <h3>Sharing your data</h3>
          <p>
            We do not sell or rent your personal data. We share only what is needed with the courier company that
            delivers your order (name, mobile number and address), with service providers that help us run the website,
            and with authorities when the law requires it.
          </p>
          <h3>Cookies and browser storage</h3>
          <p>
            Your cart and wishlist are saved in your browser. We use a necessary cookie to keep you signed in. We may also
            use analytics and advertising tools, such as Google Analytics and Meta Pixel, which use cookies to measure
            visits and the performance of our ads. You can block or delete cookies from your browser settings.
          </p>
          <h3>Keeping your data</h3>
          <p>
            We keep order records for as long as needed for accounting and legal obligations, and account data for as long
            as your account exists. We apply reasonable technical and organisational measures to protect your data.
          </p>
          <h3>Your rights</h3>
          <p>
            You can view and edit your details from your account page. You can also ask us for a copy of your data, to
            correct it, or to delete your account and data, by contacting us using the details below. We may keep what the
            law requires us to keep.
          </p>
          <h3>Changes to this policy</h3>
          <p>We may update this policy from time to time. The current version is always published on this page.</p>
        </>
      }
    >
      <p>توضح هذه السياسة البيانات الشخصية التي يجمعها متجر شيتاكي عند استخدامك للموقع، وكيف نستخدمها، وما هي اختياراتك.</p>
      <h2>البيانات التي نجمعها</h2>
      <ul>
        <li>
          <strong>بيانات الطلب:</strong> الاسم، رقم الموبايل، الدولة، المدينة، عنوان التوصيل، أي ملاحظات تكتبها، والمنتجات
          التي تطلبها.
        </li>
        <li>
          <strong>بيانات الحساب</strong> (إذا أنشأت حساباً): الاسم والبريد الإلكتروني وكلمة المرور محفوظة بصورة محمية، أو
          اسمك وبريدك من جوجل إذا سجّلت الدخول بحساب جوجل، مع عنوانك المحفوظ وسجل طلباتك وقائمة المفضلة.
        </li>
        <li>
          <strong>التقييمات:</strong> الاسم والتقييم والنص الذي ترسله مع تقييم المنتج.
        </li>
        <li>
          <strong>بيانات تقنية:</strong> صيغة مشفّرة غير قابلة للاسترجاع من عنوان الـ IP تُحفظ مع الطلبات والتقييمات لمنع
          إساءة الاستخدام، وسجلات الخادم المعتادة.
        </li>
      </ul>
      <h2>كيف نستخدم بياناتك</h2>
      <ul>
        <li>تأكيد طلباتك وتجهيزها وتوصيلها، والتواصل معك بشأنها عبر الهاتف أو واتساب.</li>
        <li>إدارة حسابك وعرض طلباتك وقائمة المفضلة.</li>
        <li>الرد على استفساراتك ومعالجة طلبات الاسترجاع والشكاوى.</li>
        <li>حماية الموقع من الاحتيال وإساءة الاستخدام، وتحسين منتجاتنا وخدمتنا.</li>
      </ul>
      <h2>الدفع</h2>
      <p>الدفع عند الاستلام نقداً، ولا نجمع أو نحفظ أي بيانات بطاقات بنكية على هذا الموقع.</p>
      <h2>مشاركة البيانات</h2>
      <p>
        لا نبيع بياناتك الشخصية ولا نؤجرها. نشارك فقط ما يلزم مع شركة الشحن التي توصّل طلبك (الاسم ورقم الموبايل
        والعنوان)، ومع مزوّدي الخدمات الذين يساعدوننا في تشغيل الموقع، ومع الجهات الرسمية إذا ألزمنا القانون بذلك.
      </p>
      <h2>ملفات الارتباط وتخزين المتصفح</h2>
      <p>
        تُحفظ سلة المشتريات وقائمة المفضلة في متصفحك. نستخدم ملف ارتباط ضرورياً لإبقائك مسجّلاً للدخول. وقد نستخدم أدوات
        تحليل وإعلان مثل Google Analytics و Meta Pixel، وهي تستخدم ملفات ارتباط لقياس الزيارات وأداء إعلاناتنا. يمكنك منع
        ملفات الارتباط أو حذفها من إعدادات المتصفح.
      </p>
      <h2>حفظ البيانات وحمايتها</h2>
      <p>
        نحتفظ بسجلات الطلبات المدة اللازمة للالتزامات المحاسبية والقانونية، وببيانات الحساب ما دام حسابك قائماً. ونطبّق
        إجراءات تقنية وتنظيمية معقولة لحماية بياناتك.
      </p>
      <h2>حقوقك</h2>
      <p>
        يمكنك الاطلاع على بياناتك وتعديلها من صفحة حسابك. ويمكنك أن تطلب منا نسخة من بياناتك أو تصحيحها أو حذف حسابك
        وبياناتك بالتواصل معنا عبر البيانات الموضحة أدناه. وقد نحتفظ بما يلزمنا القانون بحفظه.
      </p>
      <h2>تعديل السياسة</h2>
      <p>قد نحدّث هذه السياسة من وقت لآخر، وتُنشر النسخة السارية دائماً على هذه الصفحة.</p>
    </PolicyPage>
  );
}
