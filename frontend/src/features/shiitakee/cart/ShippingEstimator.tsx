"use client";

import { useId, useState } from "react";
import type { Country } from "../forms/fields";
import { shippingCity, useShippingCity } from "./shipping-city";

/** "Enter your area": picking a city re-quotes the cart with that city's delivery fee. */
export function ShippingEstimator({ countries }: { countries: Country[] }) {
  const chosen = useShippingCity();
  const id = useId();
  /* A country picked before its city: the saved choice only exists once a city is chosen. */
  const [draftCountry, setDraftCountry] = useState("");
  if (!countries.length) return null;
  const fallback = countries.find((c) => c.iso2 === "EG") ?? countries[0];
  const country = countries.find((c) => c.iso2 === (draftCountry || chosen?.country)) ?? fallback;
  const city = country.cities.some((c) => c.id === chosen?.city) ? chosen!.city : "";
  return (
    <div className="estimator">
      <h2 className="panel-h">احسب الشحن لمنطقتك</h2>
      <div className="field-row">
        {countries.length > 1 ? (
          <div className="field">
            <label htmlFor={`${id}-country`}>الدولة</label>
            <select
              id={`${id}-country`}
              value={country.iso2}
              onChange={(event) => {
                setDraftCountry(event.target.value);
                shippingCity.set(null);
              }}
            >
              {countries.map((c) => (
                <option key={c.iso2} value={c.iso2}>
                  {c.name_ar}
                </option>
              ))}
            </select>
          </div>
        ) : null}
        <div className="field">
          <label htmlFor={`${id}-city`}>المدينة / المحافظة</label>
          <select
            id={`${id}-city`}
            value={city}
            onChange={(event) => {
              setDraftCountry(country.iso2);
              shippingCity.set(event.target.value ? { country: country.iso2, city: event.target.value } : null);
            }}
          >
            <option value="">اختار المدينة</option>
            {country.cities.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name_ar}
              </option>
            ))}
          </select>
        </div>
      </div>
    </div>
  );
}
