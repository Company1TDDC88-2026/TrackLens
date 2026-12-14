import { useEffect, useId, useRef, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import { busy, failed, Info, missingRule, ruleState } from "./shared.jsx";

// Vehicle exit and entry (FR-363, #1110): one Enabled checkbox per camera,
// saved with PUT /cameras/{id}/rules/vehicle_exit_entry. The service answers
// enabled false for a camera with nothing saved, so its Event row shows
// Disabled. The thresholds are a defaults file only and are not shown here.
const rulePath = (cameraId) => `/cameras/${cameraId}/rules/vehicle_exit_entry`;

export const vehicleExitEntryState = (rule) => ruleState(rule, (configuration) => configuration.enabled === true);

// Read and saved like Man down's settings (ManDown.jsx): any edit, another
// camera or a newer save makes an answer stale.
export function useVehicleExitEntryRule(cameraId, loadSavedRule) {
  const [configuration, setConfiguration] = useState(null);
  const [enabled, setEnabled] = useState(false);
  const [loaded, setLoaded] = useState(loadSavedRule ? "loading" : "ready"); // loading | ready | absent | {failed}
  const [dirty, setDirty] = useState(false);
  const [save, setSave] = useState(null); // null | saving | {saved} | {failed} | deleting
  const [reads, setReads] = useState(0); // a delete reads the unsaved state again
  const request = useRef(0);

  useEffect(() => {
    request.current += 1;
    setSave(null);
    if (!loadSavedRule) return;
    let current = true;
    setLoaded("loading");
    get(rulePath(cameraId)).then(
      (rule) => {
        if (!current) return;
        setConfiguration(rule);
        setEnabled(rule.enabled === true);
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

  function change(value) {
    request.current += 1;
    setEnabled(value);
    setSave(null);
    setDirty(true);
  }

  async function saveRule() {
    const mine = (request.current += 1);
    setSave("saving");
    try {
      const saved = await put(rulePath(cameraId), { enabled });
      setConfiguration(saved);
      if (request.current !== mine) return;
      setSave({ saved: true });
      setDirty(false);
    } catch (error) {
      if (request.current !== mine) return;
      const messages = error.status === 422 ? Object.values(messagesOf(error.body)) : [];
      setSave({ failed: messages.join(" ") || error.message });
    }
  }

  // Clear all rules (#671): answers null, or why it failed
  async function deleteRule() {
    setSave("deleting");
    try {
      await del(rulePath(cameraId));
      setReads((n) => n + 1);
      return null;
    } catch (error) {
      setSave(null);
      return error.message;
    }
  }

  // unsaved edits discarded: the last saved state again (#673)
  function discard() {
    request.current += 1;
    setEnabled(configuration?.enabled === true);
    setSave(null);
    setDirty(false);
  }

  return { configuration, enabled, loaded, dirty, save, change, saveRule, deleteRule, discard };
}

export function VehicleExitEntrySettings({ rule, info, onInfo }) {
  const id = useId();
  const { loaded, save } = rule;
  if (loaded !== "ready")
    return (
      <>
        <h3>Vehicle exit and entry configuration</h3>
        {loaded === "loading" && <p className="muted">Loading Vehicle exit and entry settings…</p>}
        {loaded === "absent" && <p className="muted">Vehicle exit and entry settings are not available for this camera.</p>}
        {loaded.failed && (
          <p role="alert" className="admin-failed">
            Vehicle exit and entry settings not available: {loaded.failed}.
          </p>
        )}
      </>
    );
  return (
    <>
      <h3>Vehicle exit and entry configuration</h3>
      <div className="admin-info-row man-down-info-row">
        <label htmlFor={`${id}-enabled`}>
          <input
            id={`${id}-enabled`}
            type="checkbox"
            checked={rule.enabled}
            onChange={(e) => rule.change(e.target.checked)}
          />
          Enabled
        </label>
        <Info name="Enabled" textKey="Vehicle exit and entry enabled" info={info} onInfo={onInfo} />
      </div>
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
