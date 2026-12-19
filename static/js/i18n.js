/** i18n helper supporting English (en) and Tamil (ta). */
import en from "./i18n/en.js";
import ta from "./i18n/ta.js";

const DICTS = { en, ta };
let lang = localStorage.getItem("sm_lang") || "en";
document.documentElement.lang = lang;

export const getLang = () => lang;

export function setLang(next) {
  lang = next === "ta" ? "ta" : "en";
  localStorage.setItem("sm_lang", lang);
  document.documentElement.lang = lang;
}

export function toggleLang() {
  setLang(lang === "ta" ? "en" : "ta");
}

export function t(key) {
  const dict = DICTS[lang];
  return (dict && dict[key]) || key;
}
