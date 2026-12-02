import Script from "next/script";

/** Measurement IDs are plain tokens; anything else is ignored rather than injected into a script. */
const ID = /^[A-Za-z0-9-]{4,40}$/;
const clean = (value: string | undefined) => (value && ID.test(value.trim()) ? value.trim() : "");

/**
 * Google Analytics 4 and the Meta Pixel, each loaded only when its ID is set. The IDs are read on
 * the server at render time (GA_MEASUREMENT_ID, META_PIXEL_ID), not NEXT_PUBLIC_* build-time
 * values, so a prebuilt image picks them up from the container environment.
 */
export function MarketingTags() {
  const ga = clean(process.env.GA_MEASUREMENT_ID);
  const pixel = clean(process.env.META_PIXEL_ID);
  if (!ga && !pixel) return null;
  return (
    <>
      {ga ? (
        <>
          <Script src={`https://www.googletagmanager.com/gtag/js?id=${ga}`} strategy="afterInteractive" />
          <Script id="ga4" strategy="afterInteractive">
            {`window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','${ga}');`}
          </Script>
        </>
      ) : null}
      {pixel ? (
        <Script id="meta-pixel" strategy="afterInteractive">
          {`!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');fbq('init','${pixel}');fbq('track','PageView');`}
        </Script>
      ) : null}
    </>
  );
}
