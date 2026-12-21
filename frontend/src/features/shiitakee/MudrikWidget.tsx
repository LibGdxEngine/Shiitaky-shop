import Script from "next/script";
import { MudrikWidgetSkin } from "@/features/shiitakee/MudrikWidgetSkin";

/** The widget key is a plain public token; anything else is ignored rather than injected. */
const KEY = /^[A-Za-z0-9_-]{8,64}$/;

/**
 * The Mudrik chat bubble: visitors chat with «فادية» and the chats land in the Mudrik inbox.
 * MUDRIK_WIDGET_KEY is read on the server at render time, like the marketing tags, so a prebuilt
 * image picks it up from the container environment. The key is public; the server API key is not
 * and never reaches this component.
 */
export function MudrikWidget() {
  const key = process.env.MUDRIK_WIDGET_KEY?.trim() ?? "";
  if (!KEY.test(key)) return null;
  return (
    <>
      <Script src="https://mudrikai.com/widget.js" data-widget-key={key} strategy="afterInteractive" />
      <MudrikWidgetSkin />
    </>
  );
}
