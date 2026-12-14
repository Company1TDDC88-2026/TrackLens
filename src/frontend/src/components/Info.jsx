import { useEffect, useRef } from "react";

// An (i) button and its explanation, which opens over the settings beneath
// its heading, so nothing moves. The page keeps which one is open, so at most
// one is; Esc, a click outside both, or the (i) again closes it. Hover alone
// does not open it, and opening changes no setting (#424). The heading's row
// is the anchor (position: relative). One camera's settings are on the page,
// so the name is a unique id. Admin's own texts and the statistical
// settings' help from the API (#510) both use it.
export const infoId = (name) => `admin-info-${name.toLowerCase().replaceAll(" ", "-")}`;

export default function Info({ name, text, info, onInfo }) {
  const button = useRef(null);
  const textRef = useRef(null);
  const open = info === name;

  // closing only this one keeps another (i) opened by the same click
  useEffect(() => {
    if (!open) return undefined;
    const close = () => onInfo((shown) => (shown === name ? null : shown));
    const key = (e) => e.key === "Escape" && close();
    const press = (e) => {
      if (!button.current.contains(e.target) && !textRef.current?.contains(e.target)) close();
    };
    document.addEventListener("keydown", key);
    document.addEventListener("click", press);
    return () => {
      document.removeEventListener("keydown", key);
      document.removeEventListener("click", press);
    };
  }, [open, name, onInfo]);

  return (
    <>
      <button
        ref={button}
        type="button"
        className="info-button"
        aria-label={`About ${name}`}
        aria-expanded={open}
        aria-controls={open ? infoId(name) : undefined}
        onClick={() => onInfo((shown) => (shown === name ? null : name))}
      >
        i
      </button>
      {open && (
        <span ref={textRef} id={infoId(name)} className="admin-info" role="region" aria-label={`About ${name}`}>
          {text}
        </span>
      )}
    </>
  );
}
