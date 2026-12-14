import { useEffect, useId, useRef, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import { busy, failed, Info, missingRule, ruleState } from "./shared.jsx";

// the state in the Event list (#697): the service's defaults for a camera
// with nothing saved (saved false, no version) are not a saved rule
export function manDownState(rule) {
  const saved = rule.configuration;
  if (rule.loaded === "ready" && saved && (saved.saved === false || saved.version === null)) return "Default (not saved)";
  return ruleState(rule, (configuration) => configuration.enabled === true);
}

// The Man down settings, read like the Long dwell limit (#511): the numbers
// are kept as typed strings. The service answers its defaults for a camera
// without saved settings, so a 404 is absent and, like a failed read, shows no
// fields rather than made-up values (#515). Each edit changes only its own value. Save rule sends them to PUT
// /cameras/{id}/rules/man_down (#514), an empty field as null: the
// configuration service checks them (FR-177), and its 422 shows each message
// beside its field (FR-151). Any edit, another camera or a newer save makes an
// answer stale, so it marks nothing saved and replaces no values.
const MAN_DOWN_BASIC = [{ field: "lying_confirmation_duration", label: "Lying confirmation duration", seconds: true }];
const MAN_DOWN_ADVANCED = [
  { field: "upright_ratio_threshold", label: "Upright ratio threshold" },
  { field: "lying_ratio_threshold", label: "Lying ratio threshold" },
  { field: "upright_confirmation_duration", label: "Upright confirmation duration", seconds: true },
];
const NO_MAN_DOWN = {
  enabled: false,
  ...Object.fromEntries([...MAN_DOWN_BASIC, ...MAN_DOWN_ADVANCED].map(({ field }) => [field, ""])),
};
const valuesOf = (rule) =>
  rule
    ? Object.fromEntries(
        Object.keys(NO_MAN_DOWN).map((field) => [field, field === "enabled" ? rule.enabled === true : String(rule[field] ?? "")]),
      )
    : NO_MAN_DOWN;

export function useManDownRule(cameraId, loadSavedRule) {
  const [configuration, setConfiguration] = useState(null);
  const [values, setValues] = useState(NO_MAN_DOWN);
  const [loaded, setLoaded] = useState(loadSavedRule ? "loading" : "ready"); // loading | ready | absent | {failed}
  const [dirty, setDirty] = useState(false);
  const [save, setSave] = useState(null); // null | saving | {saved} | {failed} | deleting
  const [errors, setErrors] = useState({}); // field -> the service's message
  const [reads, setReads] = useState(0); // a delete reads the defaults again
  const request = useRef(0); // the edit, camera or save an answer belongs to

  useEffect(() => {
    request.current += 1;
    setSave(null);
    setErrors({});
    if (!loadSavedRule) return;
    let current = true;
    setLoaded("loading");
    get(`/cameras/${cameraId}/rules/man_down`).then(
      (rule) => {
        if (!current) return;
        setConfiguration(rule);
        setValues(valuesOf(rule));
        setDirty(false);
        setLoaded("ready");
      },
      (error) => {
        if (current) setLoaded(missingRule(error) ? "absent" : { failed: error.message });
      },
    );
    return () => {
      current = false;
    };
  }, [loadSavedRule, cameraId, reads]);

  function change(field, value) {
    request.current += 1;
    setValues((v) => ({ ...v, [field]: value }));
    setErrors((e) => ({ ...e, [field]: undefined }));
    setSave(null);
    setDirty(true);
  }

  async function saveRule() {
    const mine = (request.current += 1);
    const body = Object.fromEntries(
      Object.entries(values).map(([field, value]) => [
        field,
        field === "enabled" ? value : value === "" ? null : Number(value),
      ]),
    );
    setErrors({});
    setSave("saving");
    try {
      const saved = await put(`/cameras/${cameraId}/rules/man_down`, body);
      setConfiguration(saved);
      if (request.current !== mine) return;
      setSave({ saved: true });
      setDirty(false);
    } catch (error) {
      if (request.current !== mine) return;
      const messages = error.status === 422 ? messagesOf(error.body) : {};
      const fieldMessages = Object.fromEntries(Object.entries(messages).filter(([field]) => field in NO_MAN_DOWN));
      const other = Object.entries(messages).filter(([field]) => !(field in NO_MAN_DOWN)).map(([, m]) => m);
      setErrors(fieldMessages);
      setSave({
        failed: Object.keys(fieldMessages).length
          ? ["check the marked fields.", ...other].join(" ")
          : other.join(" ") || error.message,
      });
    }
  }

  // Clear all rules (#671): the service then answers its defaults, read
  // again, so the form shows them. Answers null, or why it failed; a failed
  // delete keeps the saved settings and the form.
  async function deleteRule() {
    setSave("deleting");
    try {
      await del(`/cameras/${cameraId}/rules/man_down`);
      setReads((n) => n + 1);
      return null;
    } catch (error) {
      setSave(null);
      return error.message;
    }
  }

  // unsaved edits discarded: the last saved settings again (#673)
  function discard() {
    request.current += 1;
    setValues(valuesOf(configuration));
    setErrors({});
    setSave(null);
    setDirty(false);
  }

  return { configuration, values, loaded, dirty, save, errors, change, saveRule, deleteRule, discard };
}

// The Man down form (FR-146, FR-147), with its values and edits from the
// caller. A field's name is its label alone; "seconds" beside it is its
// description. Advanced settings is closed at first (#630) and stays open or
// closed for the next camera, like the event; closing it removes its fields,
// but their values stay with the caller. The method is the Detector's only choice,
// Rule-based (FR-148). A field's error from the service is beneath it and
// comes first in its description (FR-151). Without read settings it shows
// only why (#515).
export function ManDownSettings({ rule, advanced, setAdvanced, info, onInfo }) {
  const id = useId();
  const { values, loaded, save, errors } = rule;
  const numberField = ({ field, label, seconds }) => (
    <div key={field}>
      <div className="admin-info-row man-down-info-row">
        <label htmlFor={`${id}-${field}`}>{label}</label>
        <Info name={label} info={info} onInfo={onInfo} />
      </div>
      <span className="admin-unit">
        <input
          id={`${id}-${field}`}
          type="number"
          step="any"
          value={values[field]}
          aria-invalid={errors[field] ? true : undefined}
          aria-describedby={
            [errors[field] && `${id}-${field}-invalid`, seconds && `${id}-${field}-unit`].filter(Boolean).join(" ") ||
            undefined
          }
          onChange={(e) => rule.change(field, e.target.value)}
        />
        {seconds && <span id={`${id}-${field}-unit`}>seconds</span>}
      </span>
      {errors[field] && (
        <small id={`${id}-${field}-invalid`} className="admin-failed">
          {errors[field]}
        </small>
      )}
    </div>
  );
  if (loaded !== "ready")
    return (
      <>
        <h3>Man down configuration</h3>
        {loaded === "loading" && <p className="muted">Loading Man down settings…</p>}
        {loaded === "absent" && <p className="muted">Man down settings are not available for this camera.</p>}
        {loaded.failed && (
          <p role="alert" className="admin-failed">
            Man down settings not available: {loaded.failed}.
          </p>
        )}
      </>
    );
  return (
    <>
      <h3>Man down configuration</h3>
      <div className="admin-info-row man-down-info-row">
        <label htmlFor={`${id}-enabled`}>
          <input
            id={`${id}-enabled`}
            type="checkbox"
            checked={values.enabled}
            onChange={(e) => rule.change("enabled", e.target.checked)}
          />
          Enabled
        </label>
        <Info name="Enabled" textKey="Man down enabled" info={info} onInfo={onInfo} />
      </div>
      <div className="admin-time">{MAN_DOWN_BASIC.map(numberField)}</div>
      <button
        type="button"
        className="admin-advanced-toggle"
        aria-expanded={advanced}
        aria-controls={advanced ? `${id}-advanced` : undefined}
        onClick={() => setAdvanced((open) => !open)}
      >
        Advanced settings
      </button>
      {advanced && (
        <div id={`${id}-advanced`} className="admin-time">
          {MAN_DOWN_ADVANCED.map(numberField)}
        </div>
      )}
      <div className="admin-actions">
        <button type="button" className="button" onClick={rule.saveRule} disabled={busy(save)}>
          Save rule
        </button>
        <div role="status" className={failed(save) ? "admin-failed" : undefined}>
          {save === "saving" && "Saving…"}
          {save?.saved && "Rule saved."}
          {save?.failed && `Rule not saved: ${save.failed}`}
        </div>
      </div>
    </>
  );
}
