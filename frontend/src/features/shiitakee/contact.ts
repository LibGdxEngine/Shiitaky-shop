/**
 * One home for the store's contact facts: the footer, the branch section, the policy pages and
 * the Organization JSON-LD all read them from here. The WhatsApp number is not here; it is an
 * admin setting (Store settings → whatsapp_number).
 */
export const STORE_ADDRESS = "مدينة العبور، الحي التاسع، منطقة عباس العقاد";
export const STORE_ADDRESS_FULL = `${STORE_ADDRESS}، القليوبية، مصر`;
export const STORE_ADDRESS_EN = "Abbas El-Akkad area, 9th District, Obour City, Qalyubia, Egypt";

/** International digits only, no +, like the WhatsApp setting. */
export const STORE_PHONE = "201044705350";

export const STORE_GEO = { latitude: 30.215385, longitude: 31.453091 };

/** schema.org PostalAddress for the branch. */
export const STORE_POSTAL_ADDRESS = {
  "@type": "PostalAddress",
  streetAddress: "Abbas El-Akkad area, 9th District",
  addressLocality: "Obour City",
  addressRegion: "Qalyubia",
  addressCountry: "EG",
};

/** "201044705350" → "+20 104 470 5350"; anything that is not an Egyptian mobile just gets its +. */
export const intlPhone = (digits: string) =>
  /^20\d{10}$/.test(digits) ? `+20 ${digits.slice(2, 5)} ${digits.slice(5, 8)} ${digits.slice(8)}` : `+${digits}`;
