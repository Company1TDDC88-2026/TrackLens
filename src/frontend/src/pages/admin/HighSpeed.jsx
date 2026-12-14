import { useEffect, useId, useRef, useState } from "react";
import { del, get, messagesOf, put } from "../../api.js";
import Info from "../../components/Info.jsx";
import HighSpeedCharts, { HighSpeedHourSelect, hourIn, hourLabel, useHighSpeedDistribution } from "./HighSpeedChart.jsx";
import { rangeText } from "../StatisticsSettings.jsx";
import { busy, deleteOff, DeleteStatus, failed, missingRule, ruleState } from "./shared.jsx";

const FIELDS = {
  rule: ["rule_enabled", "speed_limit", "t_speed"],
  statistical: ["statistical_enabled", "percentile"],
};
const UNITS = { t_speed: "seconds" };
// #1246: the limit is shown as saved, in box heights per second
const SPEED_LIMIT_UNIT = "box heights/s";
const REFERENCE_PERCENTILE = 95;

export const highSpeedState = (rule) => ruleState(rule, ({ Human, Vehicle }) =>
  [Human, Vehicle].some((group) => group.rule_enabled || group.statistical_enabled),
);

export function useHighSpeedRule(cameraId, loadSavedRule, shown) {
  const path = `/cameras/${cameraId}/rules/high_speed`;
  const [configuration, setConfiguration] = useState(null);
  const [loaded, setLoaded] = useState(loadSavedRule ? "loading" : "ready");
  const [metadata, setMetadata] = useState(null);
  const [draft, setDraft] = useState({});
  const [validateAll, setValidateAll] = useState(false);
  const [save, setSave] = useState(null); // null | saving | {saved} | {conflict} | {failed} | deleting | deleted | {deleteFailed}
  const [errors, setErrors] = useState({}); // "<class>.<field>" -> the service's message (#903)
  const [loads, setLoads] = useState(0); // a reload after a 409 reads the saved settings again
  const request = useRef(0); // the edit or save an answer belongs to

  useEffect(() => {
    if (!loadSavedRule) return;
    let current = true;
    get(path).then(
      (saved) => {
        if (!current) return;
        setConfiguration(saved);
        discard();
        setSave(null);
        setLoaded("ready");
      },
      (error) => current && setLoaded(missingRule(error) ? "ready" : { failed: error.message }),
    );
    return () => { current = false; };
  }, [loadSavedRule, path, loads]);

  useEffect(() => {
    if (!loadSavedRule || !shown) return;
    let current = true;
    get(`${path}/parameters`).then(
      (response) => current && setMetadata(response),
      (error) => current && setMetadata({ failed: error.message }),
    );
    return () => { current = false; };
  }, [loadSavedRule, path, shown]);

  function change(classType, field, value) {
    request.current += 1;
    setDraft((current) => ({ ...current, [classType]: { ...current[classType], [field]: value } }));
    setErrors((current) => ({ ...current, [`${classType}.${field}`]: undefined }));
    setSave((current) => (current === "saving" ? current : null));
  }

  function discard() {
    request.current += 1;
    setDraft({});
    setErrors({});
    setValidateAll(false);
  }

  // Success only after the answer, and only for the draft it saved (FR-211,
  // #903); every failure keeps the draft. A 409 keeps the loaded version, so
  // nothing is overwritten until the saved settings are reloaded.
  async function saveRule(body) {
    const mine = (request.current += 1);
    setErrors({});
    setSave("saving");
    try {
      const saved = await put(path, body);
      setConfiguration(saved);
      if (request.current !== mine) return setSave(null);
      discard();
      setSave({ saved: true });
    } catch (error) {
      if (request.current !== mine) return setSave(null);
      const messages = Object.entries(error.status === 422 ? messagesOf(error.body) : {});
      const fieldMessages = Object.fromEntries(messages.filter(([field]) => field.includes(".")));
      const other = messages.filter(([field]) => !field.includes(".")).map(([, message]) => message);
      setErrors(fieldMessages);
      setSave(error.status === 409 ? { conflict: true } : {
        failed: Object.keys(fieldMessages).length
          ? ["check the marked fields.", ...other].join(" ")
          : other.join(" ") || error.message,
      });
    }
  }

  async function deleteRule() {
    setSave("deleting");
    try {
      await del(path);
      setConfiguration(null);
      discard();
      setSave("deleted");
      return null;
    } catch (error) {
      setSave({ deleteFailed: error.message });
      return error.message;
    }
  }

  return {
    cameraId, configuration, loaded, metadata, draft, validateAll, setValidateAll, save, errors,
    dirty: Object.keys(draft).length > 0, stored: configuration !== null, change, discard, saveRule, deleteRule,
    reload: () => setLoads((n) => n + 1),
  };
}

// FR-189 (#930): the camera's High speed statistical baseline readiness,
// read from GET /cameras/{camera_id}/baselines like StatisticsSettings.jsx
// reads it for Direction/Dwell, but shown here instead: #919 routes every
// High speed view through HighSpeedEditor, never through StatisticsSettings
// (Admin.jsx skips it for eventType "high_speed"), so the DETECTORS-map
// pattern that issue wrote does not apply. The Rule-based reference also
// uses the baseline entry's timezone.
export function useHighSpeedBaselines(cameraId, shown) {
  const [baselines, setBaselines] = useState("loading"); // loading | response | {failed}
  useEffect(() => {
    if (!shown) return;
    let current = true;
    setBaselines("loading");
    get(`/cameras/${cameraId}/baselines`).then(
      (response) => current && setBaselines(response),
      (error) => current && setBaselines({ failed: error.message }),
    );
    return () => { current = false; };
  }, [cameraId, shown]);
  return baselines;
}

function highSpeedBaseline(baselines) {
  return baselines.baselines?.find((baseline) => baseline.feature === "high_speed");
}

// Keep a short baseline summary; each histogram shows the selected hour
// and class's count and readiness, without a separate hourly table (FR-189).
function HighSpeedBaselineStatus({ baselines }) {
  if (baselines === "loading") {
    return (
      <section aria-label="Baseline status" className="admin-baseline-status">
        <p className="muted">Loading baseline status…</p>
      </section>
    );
  }
  if (baselines.failed) {
    return (
      <section aria-label="Baseline status" className="admin-baseline-status">
        <p role="alert" className="admin-failed">
          Baseline status not loaded: {baselines.failed}
        </p>
      </section>
    );
  }
  const entry = highSpeedBaseline(baselines);
  return (
    <section aria-label="Baseline status" className="admin-baseline-status">
      {!entry ? (
        <p className="muted">No baseline data</p>
      ) : (
        <p>{entry.n} tracks in this baseline. At least {entry.n_min} tracks are needed per class and hour.</p>
      )}
    </section>
  );
}

function invalidNumber(value, parameter) {
  const number = Number(value);
  return value === null || value === "" || !Number.isFinite(number)
    || number < (parameter.min ?? -Infinity) || number > (parameter.max ?? Infinity)
    || number <= (parameter.min_exclusive ?? -Infinity) || number >= (parameter.max_exclusive ?? Infinity);
}

function HighSpeedReference({ cameraId, classType, hour, timezone }) {
  // Passing no saved percentile makes the request ask explicitly for P95.
  const { chart, pending } = useHighSpeedDistribution(cameraId, classType, hour, null, REFERENCE_PERCENTILE);
  const context = `Camera ${cameraId}, ${classType}, ${hourLabel(hour)} (${timezone})`;
  if (pending || chart === "loading") return <p className="muted">{context}: Loading speed reference…</p>;
  if (chart.missing || chart.failed) return <p className="muted">{context}: Baseline unavailable.</p>;
  // an inactive class and hour, e.g. a baseline started again after #1246
  if (!chart.active || !Number.isFinite(chart.threshold)) {
    return <p className="muted">{context}: P{REFERENCE_PERCENTILE}: collecting data</p>;
  }
  return (
    <p>
      {context}: P{REFERENCE_PERCENTILE}: {Number(chart.threshold.toPrecision(3))} {SPEED_LIMIT_UNIT}
    </p>
  );
}

function HighSpeedField({ parameter, field, value, invalid, error, cleared, onChange, info, onInfo, reference }) {
  const id = useId();
  const { label, help } = parameter;
  const speedLimit = field === "speed_limit";
  const range = rangeText(parameter);
  const checkbox = typeof value === "boolean";
  return (
    <div>
      <div className="admin-info-row">
        <label htmlFor={id}>{speedLimit ? `${label} (${SPEED_LIMIT_UNIT})` : label}</label>
        <Info
          name={label}
          text={help}
          info={info === id ? label : null}
          onInfo={(update) => onInfo((open) => {
            const next = update(open === id ? label : null);
            return next ? id : open === id ? null : open;
          })}
        />
      </div>
      {checkbox ? (
        <input id={id} type="checkbox" checked={value} onChange={(event) => onChange(event.target.checked)} />
      ) : (
        <>
          <div className="admin-unit">
            <input
              id={id}
              type="number"
              min={parameter.min}
              max={parameter.max}
              step="any"
              value={value ?? ""}
              aria-invalid={invalid || Boolean(error) || undefined}
              aria-describedby={[cleared && `${id}-cleared`, speedLimit && `${id}-hint`, range && `${id}-range`, error && `${id}-error`].filter(Boolean).join(" ") || undefined}
              onChange={(event) => onChange(event.target.value)}
            />
            {UNITS[field] && <span>{UNITS[field]}</span>}
          </div>
          {cleared && (
            <small id={`${id}-cleared`} className="admin-failed">
              The unit has changed to {SPEED_LIMIT_UNIT}. High speed is off until you save a new threshold.
            </small>
          )}
          {speedLimit && (
            <small id={`${id}-hint`} className="muted">
              At 1 box height/s, an object moves the height of its own bounding box in one second.
            </small>
          )}
          {range && (
            <small id={`${id}-range`} className={invalid ? "admin-failed" : "muted"}>
              {invalid ? `Enter a number. ${range}.` : range}
            </small>
          )}
          {error && <small id={`${id}-error`} className="admin-failed">{error}</small>}
          {reference}
        </>
      )}
    </div>
  );
}

export function HighSpeedEditor({ rule, detector, baselines, onDelete, info, onInfo }) {
  const [selectedHour, setSelectedHour] = useState(null);
  const { configuration, draft, errors, loaded, metadata, save, validateAll } = rule;
  const statistical = detector === "statistical";
  const fields = FIELDS[detector];
  const { classes, parameters } = metadata ?? {};
  const savedOf = (classType, field) => configuration?.[classType]?.[field] ?? parameters[field].default;
  const valueOf = (classType, field) => draft[classType]?.[field] ?? savedOf(classType, field);
  // a saved file whose image-unit limit the service cleared (#1246)
  const cleared = (classType) => configuration?.[classType]?.speed_limit === null;
  const invalid = (classType, field) =>
    typeof parameters[field].default !== "boolean" && invalidNumber(valueOf(classType, field), parameters[field]);
  const ready = loaded === "ready" && Boolean(parameters);
  const timezone = highSpeedBaseline(baselines)?.timezone;
  const hour = timezone ? (selectedHour ?? hourIn(timezone)) : null;
  const hiddenInvalid = ready && validateAll
    && classes.some((classType) => Object.keys(parameters).some(
      (field) => parameters[field].editable && !fields.includes(field) && invalid(classType, field),
    ));

  function saveSettings() {
    const classFields = Object.keys(parameters).filter((field) => parameters[field].editable);
    if (classes.some((classType) => classFields.some((field) => invalid(classType, field)))) {
      rule.setValidateAll(true);
      return;
    }
    const body = {
      version: configuration?.version ?? null,
      n_min: configuration?.n_min ?? parameters.n_min.default,
      timezone: configuration?.timezone ?? parameters.timezone.default,
    };
    for (const classType of classes) {
      body[classType] = Object.fromEntries(classFields.map((field) => {
        const value = valueOf(classType, field);
        return [field, typeof value === "boolean" ? value : Number(value)];
      }));
    }
    rule.saveRule(body);
  }

  const loadError = loaded.failed ?? metadata?.failed;
  const notSaved = statistical ? "Settings not saved:" : "Rule not saved:";
  return (
    <>
      {statistical && <HighSpeedBaselineStatus baselines={baselines} />}
      <h3>{statistical ? "Statistical High speed configuration" : "High speed configuration"}</h3>
      <p>{statistical ? "Statistical detection uses completed-track processing." : "Rule detection runs live after confirmation."}</p>
      {loadError && <p role="alert" className="admin-failed">High speed settings could not load. {loadError}</p>}
      {!ready && !loadError && <p className="muted">Loading High speed settings…</p>}
      {!statistical && ready && timezone && (
        <HighSpeedHourSelect timezone={timezone} hour={hour} onChange={setSelectedHour} />
      )}
      {ready && classes.map((classType) => (
        <fieldset key={classType} className="admin-advanced">
          <legend>{classType}</legend>
          {fields.map((field) => (
            <HighSpeedField
              key={field}
              field={field}
              parameter={parameters[field]}
              value={valueOf(classType, field)}
              invalid={(validateAll || field in (draft[classType] ?? {})) && invalid(classType, field)}
              error={errors[`${classType}.${field}`]}
              cleared={field === "speed_limit" && cleared(classType)}
              onChange={(value) => rule.change(classType, field, value)}
              info={info}
              onInfo={onInfo}
              reference={field === "speed_limit" && (hour !== null ? (
                <HighSpeedReference
                  key={`${hour}:${savedOf(classType, "t_speed")}`}
                  cameraId={rule.cameraId} classType={classType} hour={hour} timezone={timezone}
                />
              ) : (
                <p className="muted">
                  Camera {rule.cameraId}, {classType}: {baselines === "loading" ? "Loading speed reference…" : "Baseline unavailable."}
                </p>
              ))}
            />
          ))}
        </fieldset>
      ))}
      {statistical && ready && (
        <HighSpeedCharts
          key={rule.cameraId}
          cameraId={rule.cameraId}
          baselines={baselines}
          classes={classes}
          savedOf={(classType) => savedOf(classType, "percentile")}
          draftOf={(classType) => valueOf(classType, "percentile")}
        />
      )}
      {hiddenInvalid && (
        <p role="alert" className="admin-failed">
          Check the required settings in the {statistical ? "Rule-based" : "Statistical"} view before saving.
        </p>
      )}
      <div className="admin-actions">
        <button type="button" className="button" onClick={saveSettings} disabled={!ready || busy(save)}>
          {statistical ? "Save settings" : "Save rule"}
        </button>
        <button type="button" className="button secondary" onClick={onDelete} disabled={deleteOff(rule)}>
          Delete rule
        </button>
        <p role="status" className={failed(save) || save?.conflict ? "admin-failed" : undefined}>
          {save === "saving" && "Saving…"}
          {save?.saved && (statistical ? "Settings saved." : "Rule saved.")}
          {save?.conflict && `${notSaved} the settings were changed elsewhere since they were loaded.`}
          {save?.failed && `${notSaved} ${save.failed}`}
          <DeleteStatus save={save} />
        </p>
        {save?.conflict && (
          <button type="button" className="button secondary" onClick={rule.reload}>
            Reload saved settings
          </button>
        )}
      </div>
    </>
  );
}
