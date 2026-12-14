import { useEffect, useState } from "react";
import { transition } from "../api.js";

// Shared by the navbar and the URL reader, so each page has one address.
const PAGES = {
  home: { label: "Home", href: "#/" },
  events: { label: "Events", href: "#/events" },
  timeline: { label: "Timeline", href: "#/timeline" },
  testing: { label: "Testing", href: "#/testing" },
  admin: { label: "Admin", href: "#/admin" },
};

const { testing, ...DEFAULT_PAGES } = PAGES;

export default function useNavigation(testingEnabled) {
  const [hash, setHash] = useState(() => location.hash);
  const pages = testingEnabled ? PAGES : DEFAULT_PAGES;
  const path = hash.split("?")[0];
  const page = Object.keys(pages).find((key) => pages[key].href === path) ?? "home";

  useEffect(() => {
    const onHash = () => transition(() => setHash(location.hash), "tab");
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  function navigate(nextPage) {
    location.hash = pages[nextPage].href;
  }

  return { page, pages, navigate };
}
