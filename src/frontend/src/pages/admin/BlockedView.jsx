import { useEffect, useId, useState } from "react";
import { del, get, messagesOf, post, put } from "../../api.js";
import Info from "../../components/Info.jsx";
import ConfirmDialog from "./ConfirmDialog.jsx";
import { busy, missingRule, ruleState } from "./shared.jsx";

const duration = "confirmation_seconds";

export function useBlockedView(cameraId, loadSavedRule) {
  const [settings, setSettings] = useState(loadSavedRule ? "loading" : null);
  const [reads, setReads] = useState(0);
  const [draft, setDraft] = useState(null);
  const [save, setSave] = useState(null);
  const url = `/cameras/${cameraId}/rules/blocked_view`;

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    setSettings("loading");
    get(url).then(
      (response) => current && setSettings(response),
      (error) => current && setSettings(missingRule(error) ? null : { failed: error.message }),
    );
    return () => {
      current = false;
    };
  }, [loadSavedRule, url, reads]);

  const loaded = settings === "loading" ? "loading"
    : settings === null || settings.parameters ? "ready"
    : { failed: settings.failed ?? "Invalid settings response." };
  const values = draft ?? (settings?.parameters && {
    enabled: settings.enabled,
    [duration]: String(settings[duration]),
  });
  const dirty = draft !== null && (
    draft.enabled !== settings.enabled || draft[duration] !== String(settings[duration])
  );

  function change(name, value) {
    setDraft({ ...values, [name]: value });
    if (!save?.conflict) setSave(null);
  }

  function discard() {
    setDraft(null);
    setSave(null);
  }

  function reload() {
    discard();
    setSettings("loading");
    setReads((n) => n + 1);
  }

  async function saveSettings() {
    setSave("saving");
    try {
      const saved = await put(url, {
        version: settings.version ?? null,
        enabled: values.enabled,
        [duration]: values[duration] === "" ? null : Number(values[duration]),
      });
      setSettings(saved);
      setDraft(null);
      setSave("saved");
    } catch (error) {
      const invalid = error.status === 422 ? messagesOf(error.body) : {};
      setSave(error.status === 409 ? { conflict: true }
        : Object.keys(invalid).length ? { invalid }
        : { failed: error.message });
    }
  }

  async function deleteRule() {
    setSave("deleting");
    try {
      await del(url);
      reload();
      return null;
    } catch (error) {
      setSave({ deleteFailed: error.message });
      return error.message;
    }
  }

  return { settings, loaded, values, dirty, change, discard, reload, save, saveSettings, deleteRule };
}

export function blockedViewState({ settings, loaded }) {
  const configuration = settings?.saved ? settings : null;
  return ruleState({ configuration, loaded }, (configuration) => configuration.enabled);
}

const captureLabel = "Capture new reference";
const calibrationLabels = {
  no_reference: "No reference",
  calibrating: "Calibrating",
  insufficient_reference: "Insufficient reference",
  ready: "Reference ready",
};

function ReferenceCapture({ cameraId, info, onInfo }) {
  const [confirm, setConfirm] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [status, setStatus] = useState(null);
  const [requestError, setRequestError] = useState(null);
  const [statusError, setStatusError] = useState(null);
  const url = `/cameras/${cameraId}/rules/blocked_view/calibration`;

  useEffect(() => {
    let active = true;
    let timer;
    async function readStatus() {
      try {
        const answer = await get(url);
        if (active) {
          setStatus(answer.state);
          setStatusError(null);
        }
      } catch (error) {
        if (active) setStatusError(error.message);
      } finally {
        if (active) timer = setTimeout(readStatus, 2000);
      }
    }
    readStatus();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [url, requesting]);

  async function capture() {
    setConfirm(false);
    setRequestError(null);
    setRequesting(true);
    try {
      await post(url);
    } catch (error) {
      setRequestError(error.message);
    } finally {
      setRequesting(false);
    }
  }

  return (
    <>
      <div className="admin-info-row">
        <button type="button" className="button secondary" disabled={requesting} onClick={() => setConfirm(true)}>
          {captureLabel}
        </button>
        <Info
          name={captureLabel}
          text="Capture while the camera view is clear. Visual detection pauses during capture and resumes according to the saved settings."
          info={info}
          onInfo={onInfo}
        />
      </div>
      <p role="status">{calibrationLabels[status]}</p>
      {requestError && <p role="alert" className="admin-failed">Reference capture request failed. {requestError}</p>}
      {statusError && <p className="admin-failed">Reference status unavailable. {statusError}</p>}
      {confirm && (
        <ConfirmDialog
          title={captureLabel}
          message="Confirm that the camera view is clear before capturing a new reference."
          confirm={captureLabel}
          onConfirm={capture}
          onCancel={() => setConfirm(false)}
        />
      )}
    </>
  );
}

export function BlockedViewSettings({ rule, info, onInfo }) {
  const { settings, loaded, values, dirty, change, reload, save, saveSettings } = rule;
  const id = useId();
  if (loaded === "loading") return <p className="muted">Loading Blocked camera view settings…</p>;
  if (!settings?.parameters) {
    return (
      <p role="alert" className="admin-failed">
        Blocked camera view settings not loaded. {loaded.failed}
      </p>
    );
  }

  const { parameters } = settings;
  const working = busy(save);
  const invalid = save?.invalid ?? {};
  const fieldError = (name) => invalid[name] && (
    <small id={`${id}-${name}-error`} className="admin-failed">{invalid[name]}</small>
  );
  const limits = parameters[duration];
  return (
    <>
      <h3>Blocked camera view settings</h3>
      {dirty && <p>Unsaved changes. Save settings to apply them.</p>}
      <div className="admin-info-row">
        <label>
          <input
            type="checkbox"
            checked={values.enabled}
            disabled={working}
            aria-invalid={Boolean(invalid.enabled) || undefined}
            aria-describedby={invalid.enabled ? `${id}-enabled-error` : undefined}
            onChange={(event) => change("enabled", event.target.checked)}
          />
          {parameters.enabled.label}
        </label>
        <Info name={parameters.enabled.label} text={parameters.enabled.help} info={info} onInfo={onInfo} />
      </div>
      {fieldError("enabled")}
      <div className="admin-info-row">
        <label htmlFor={`${id}-duration`}>{limits.label}</label>
        <Info name={limits.label} text={limits.help} info={info} onInfo={onInfo} />
      </div>
      <small id={`${id}-range`} className="muted">{limits.min}–{limits.max} seconds</small>
      <input
        id={`${id}-duration`}
        type="number"
        min={limits.min}
        max={limits.max}
        step={1}
        value={values[duration]}
        disabled={working}
        aria-invalid={Boolean(invalid[duration]) || undefined}
        aria-describedby={invalid[duration] ? `${id}-range ${id}-${duration}-error` : `${id}-range`}
        onChange={(event) => change(duration, event.target.value)}
      />
      {fieldError(duration)}
      <div className="admin-actions">
        <button type="button" className="button" disabled={working} onClick={saveSettings}>
          Save settings
        </button>
        <p role="status" className={typeof save === "object" && save ? "admin-failed" : undefined}>
          {{ saving: "Saving…", saved: "Settings saved.", deleting: "Deleting…" }[save]}
          {save?.conflict && "Settings not saved. Another session changed them. Reload the saved settings and try again."}
          {save?.invalid && (invalid.version ?? "Settings not saved. Correct the marked values.")}
          {save?.failed && `Settings not saved. ${save.failed}`}
          {save?.deleteFailed && `Settings not deleted. ${save.deleteFailed}`}
        </p>
        {save?.conflict && (
          <button type="button" className="button secondary" onClick={reload}>Reload saved settings</button>
        )}
      </div>
      <ReferenceCapture key={settings.camera_id} cameraId={settings.camera_id} info={info} onInfo={onInfo} />
    </>
  );
}
