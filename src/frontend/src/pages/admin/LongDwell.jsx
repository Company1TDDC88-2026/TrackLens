import { useEffect, useId, useRef, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import { busy, deleteOff, DeleteStatus, failed, Info, missingRule, ruleState } from "./shared.jsx";

// the state in the Event list (#697): a saved limit enables the rule
export const longDwellState = (rule) => ruleState(rule, (saved) => saved.max_seconds > 0);

// The UI's check of a Long dwell time before saving (FR-106, ADR 0016 section
// 3): whole minutes 0 or more, whole seconds 0 to 59, a total of 1 to 600 s.
// An empty field counts as 0; null is text the number field could not read,
// which the browser also reports as empty. Returns minutes, seconds or total
// -> message; a total out of range marks both fields with one message.
const WHOLE = /^\d*$/;
const maxSecondsOf = ({ minutes, seconds }) => 60 * Number(minutes) + Number(seconds);

function dwellErrors(time) {
  const errors = {};
  if (time.minutes === null || !WHOLE.test(time.minutes)) errors.minutes = "Enter whole minutes, 0 or more.";
  if (time.seconds === null || !WHOLE.test(time.seconds) || Number(time.seconds) > 59) errors.seconds = "Enter whole seconds from 0 to 59.";
  if (Object.keys(errors).length) return errors;
  const total = maxSecondsOf(time);
  if (total < 1) return { total: "Enter at least 1 second." };
  if (total > 600) return { total: `${time.minutes || 0} min ${time.seconds || 0} s is too long. Enter at most 10 minutes.` };
  return {};
}

// The Long dwell limit, the same way as a grid rule: read, typed values kept
// as strings, and a save whose answer only counts if nothing changed since.
// An invalid time is shown at its field and nothing is sent; a 422 shows the
// API's message for both fields; a 200 may carry warnings, such as for 600 s
// (FR-068), which are shown after the save. A delete empties both fields.
const NO_TIME = { minutes: "", seconds: "" };
const timeOf = (rule) =>
  rule ? { minutes: String(Math.floor(rule.max_seconds / 60)), seconds: String(rule.max_seconds % 60) } : NO_TIME;

export function useLongDwellRule(cameraId, loadSavedRule) {
  const [configuration, setConfiguration] = useState(null);
  const [time, setTime] = useState(NO_TIME);
  const [errors, setErrors] = useState({}); // minutes | seconds | total -> message
  const [save, setSave] = useState(null); // null | saving | {warnings} | deleting | deleted | {failed} | {deleteFailed}
  const [loaded, setLoaded] = useState(loadSavedRule ? "loading" : "ready"); // loading | ready | {failed}
  const [dirty, setDirty] = useState(false);
  const edits = useRef(0);

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    setLoaded("loading");
    get(`/cameras/${cameraId}/rules/long_dwell`).then(
      (rule) => {
        if (!current) return;
        setConfiguration(rule);
        setTime(timeOf(rule));
        setDirty(false);
        setLoaded("ready");
      },
      (error) => {
        if (current) setLoaded(missingRule(error) ? "ready" : { failed: error.message });
      },
    );
    return () => {
      current = false;
    };
  }, [loadSavedRule, cameraId]);

  function change(field, value) {
    edits.current += 1;
    setTime((t) => ({ ...t, [field]: value }));
    setErrors((e) => ({ ...e, [field]: undefined, total: undefined }));
    setSave(null);
    setDirty(true);
  }

  async function saveRule() {
    const invalid = dwellErrors(time);
    setErrors(invalid);
    if (Object.keys(invalid).length) return;
    const edit = edits.current;
    setSave("saving");
    try {
      const saved = await put(`/cameras/${cameraId}/rules/long_dwell`, { max_seconds: maxSecondsOf(time) });
      setConfiguration(saved);
      const { warnings = [] } = saved;
      if (edits.current === edit) {
        setSave({ warnings });
        setDirty(false);
      }
    } catch (error) {
      if (edits.current !== edit) return;
      const messages = error.status === 422 ? Object.values(messagesOf(error.body)) : [];
      if (messages.length) {
        setErrors({ total: messages.join(" ") });
        setSave(null);
      } else {
        setSave({ failed: error.message });
      }
    }
  }

  // answers null, or why it failed (#671)
  async function deleteRule() {
    const edit = edits.current;
    setSave("deleting");
    try {
      await del(`/cameras/${cameraId}/rules/long_dwell`);
      setConfiguration(null);
      if (edits.current === edit) {
        setTime(NO_TIME);
        setErrors({});
        setDirty(false);
        setSave("deleted");
      }
      return null;
    } catch (error) {
      if (edits.current === edit) setSave({ deleteFailed: error.message });
      return error.message;
    }
  }

  // unsaved edits discarded: the last saved limit again (#673)
  function discard() {
    edits.current += 1;
    setTime(timeOf(configuration));
    setErrors({});
    setSave(null);
    setDirty(false);
  }

  return { configuration, time, errors, save, loaded, dirty, stored: configuration !== null, change, saveRule, deleteRule, discard };
}

// The fields stand side by side with the messages beneath them, outside the
// labels, so a field's name stays "Minutes" or "Seconds"; aria-describedby
// makes its own message, or the total's, its description.
const TIME_FIELDS = [
  { field: "minutes", label: "Minutes" },
  { field: "seconds", label: "Seconds", max: 59 },
];

export function LongDwellEditor({ rule, onDelete, info, onInfo }) {
  const id = useId();
  const { time, errors, save, loaded } = rule;
  const messageId = (key) => `${id}-${key}-invalid`;
  const describedBy = (field) =>
    [errors[field] && messageId(field), errors.total && messageId("total")].filter(Boolean).join(" ") || undefined;
  const messages = [
    ...TIME_FIELDS.filter(({ field }) => errors[field]).map(({ field, label }) => [field, `${label}: ${errors[field]}`]),
    ...(errors.total ? [["total", errors.total]] : []),
  ];
  return (
    <>
      <h3>Long dwell configuration</h3>
      <div className="admin-info-row">
        <p>The longest time anyone may stay anywhere in the camera view.</p>
        <Info name="Long dwell time" info={info} onInfo={onInfo} />
      </div>
      <div className="admin-time">
        {TIME_FIELDS.map(({ field, label, max }) => (
          <div key={field}>
            <label htmlFor={`${id}-${field}`}>{label}</label>
            <input
              id={`${id}-${field}`}
              type="number"
              value={time[field] ?? ""}
              min={0}
              max={max}
              step={1}
              aria-invalid={describedBy(field) ? true : undefined}
              aria-describedby={describedBy(field)}
              onChange={(e) => rule.change(field, e.target.validity.badInput ? null : e.target.value)}
            />
          </div>
        ))}
      </div>
      {messages.map(([key, message]) => (
        <small key={key} id={messageId(key)} className="admin-failed">
          {message}
        </small>
      ))}
      {loaded.failed && (
        <p role="alert" className="admin-failed">
          Saved rule not loaded: {loaded.failed}. Saving is off so the saved rule is not replaced.
        </p>
      )}
      {/* the last row of the panel (#668); the warnings stay outside the
          status, which reads "Rule saved." */}
      <div className="admin-actions">
        <button
          type="button"
          className="button"
          onClick={rule.saveRule}
          disabled={busy(save) || loaded !== "ready"}
        >
          Save rule
        </button>
        <button type="button" className="button secondary" onClick={onDelete} disabled={deleteOff(rule)}>
          Delete rule
        </button>
        <div role="status" className={failed(save) ? "admin-failed" : undefined}>
          {save === "saving" && "Saving…"}
          {save?.warnings && "Rule saved."}
          {save?.failed && `Rule not saved: ${save.failed}`}
          <DeleteStatus save={save} />
        </div>
        {save?.warnings?.length > 0 && (
          <ul>
            {save.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        )}
      </div>
    </>
  );
}
