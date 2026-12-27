/** Pure rules for the "List your service" form. They mirror the server's checks so mistakes are caught early. */
import { CITIES, toMinor } from "./format.js";

export const DAY_ORDER = [1, 2, 3, 4, 5, 6, 0]; // Monday first
export const DRAFT_KEY = "fixitnow_listing_draft";
export const OTHER_CITY = "__other";

export const blankListing = () => ({
  categorySlug: "", headline: "", bio: "", experienceYears: "0", hourlyRate: "",
  cityChoice: CITIES[0].name, cityName: "", pin: null, serviceRadiusKm: "10",
  hours: Object.fromEntries(DAY_ORDER.map((d) => [d, { on: d >= 1 && d <= 6, start: 9, end: 18 }])),
});

/** A saved draft may be old or damaged: keep only values of the expected shape. */
export function restoreDraft(raw) {
  const base = blankListing();
  try {
    const saved = JSON.parse(raw || "null");
    if (!saved || typeof saved !== "object") return base;
    for (const key of ["categorySlug", "headline", "bio", "experienceYears", "hourlyRate", "cityChoice", "cityName", "serviceRadiusKm"]) {
      if (typeof saved[key] === "string") base[key] = saved[key];
    }
    if (Number.isFinite(saved.pin?.lat) && Number.isFinite(saved.pin?.lng)) base.pin = { lat: saved.pin.lat, lng: saved.pin.lng };
    for (const day of DAY_ORDER) {
      const h = saved.hours?.[day];
      if (h && typeof h.on === "boolean" && Number.isInteger(h.start) && Number.isInteger(h.end)) base.hours[day] = { on: h.on, start: h.start, end: h.end };
    }
  } catch { /* start fresh */ }
  return base;
}

export const cityOf = (form) => (form.cityChoice === OTHER_CITY ? form.cityName.trim() : form.cityChoice);
/** The map point: the captured location if there is one, otherwise the chosen city's centre. */
export function pointOf(form) {
  if (form.pin) return form.pin;
  const city = CITIES.find((c) => c.name === form.cityChoice);
  return city ? { lat: city.lat, lng: city.lng } : null;
}

const wholeBetween = (value, min, max) => /^\d+$/.test(String(value).trim()) && Number(value) >= min && Number(value) <= max;

/** First problem on a step (0 service, 1 price and area, 2 hours), or "" when the step is complete. */
export function stepError(step, form) {
  if (step === 0) {
    if (!form.categorySlug) return "Choose the service you offer.";
    if (form.headline.trim().length < 5) return "Write a headline of at least 5 characters.";
    if (!wholeBetween(form.experienceYears, 0, 60)) return "Experience must be a whole number from 0 to 60.";
  }
  if (step === 1) {
    const minor = toMinor(form.hourlyRate);
    if (minor === null || minor < 5000 || minor > 10000000) return "Enter an hourly rate from ₹50 to ₹1,00,000.";
    if (cityOf(form).length < 2) return "Enter the city you work in.";
    if (!pointOf(form)) return "For a city that is not in the list, press “Use my current location”.";
    if (!wholeBetween(form.serviceRadiusKm, 1, 100)) return "Travel distance must be from 1 to 100 km.";
  }
  if (step === 2) {
    const open = DAY_ORDER.filter((d) => form.hours[d].on);
    if (!open.length) return "Turn on at least one working day.";
    if (open.some((d) => form.hours[d].end <= form.hours[d].start)) return "Each day must end after it starts.";
  }
  return "";
}

export function accountError(account) {
  if (account.name.trim().length < 2) return "Enter your full name.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(account.email.trim())) return "Enter a valid email address.";
  const phone = account.phone.trim();
  const digits = phone.replace(/\D/g, "").length;
  if (!/^\+?[0-9][0-9 -]*$/.test(phone) || digits < 7 || digits > 15 || phone.length > 20) return "Enter a mobile number with 7 to 15 digits.";
  if (account.password.length < 8) return "Choose a password of at least 8 characters.";
  return "";
}

/** Body for PUT /providers/me. */
export function toProfileBody(form) {
  const { lat, lng } = pointOf(form);
  return {
    categorySlug: form.categorySlug, headline: form.headline.trim(), bio: form.bio.trim(),
    hourlyRate: toMinor(form.hourlyRate) / 100, city: cityOf(form), lat, lng,
    serviceRadiusKm: Number(form.serviceRadiusKm), experienceYears: Number(form.experienceYears), isActive: true,
    availability: DAY_ORDER.filter((d) => form.hours[d].on).map((d) => ({ weekday: d, startHour: form.hours[d].start, endHour: form.hours[d].end })),
  };
}
