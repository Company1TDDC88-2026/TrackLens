import { useCallback, useEffect, useState } from "react";
import { API, del, eventLabel, fullTime, get, post } from "../api.js";
import ConfirmDialog from "./admin/ConfirmDialog.jsx";
import "./Testing.css";

const SESSIONS = "/test-sessions";
const TOPICS = { frame: "Frame", track: "Track" };
const METHODS = { "rule-based": "Rule-based", statistical: "Statistical" };

export default function Testing() {
  const [runs, setRuns] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const active = runs?.active;

  useEffect(() => {
    let current = true;
    get(SESSIONS).then(
      (value) => { if (current) setRuns(value); },
      (failure) => { if (current) setError(failure.message); },
    );
    return () => { current = false; };
  }, []);

  const updateCount = useCallback((id, count) => {
    setRuns((value) => ({
      ...value,
      completed: value.completed.map((run) => run.id === id ? { ...run, detection_count: count } : run),
    }));
  }, []);

  async function refresh(action) {
    setBusy(true);
    setError(null);
    try {
      if (action) await post(action);
      setRuns(await get(SESSIONS));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  async function removeRun(id) {
    setBusy(true);
    setNotice(null);
    try {
      let alreadyDeleted = false;
      try {
        await del(`${SESSIONS}/${id}`);
      } catch (failure) {
        if (failure.status !== 404) throw failure;
        alreadyDeleted = true;
      }
      setRuns((value) => ({
        ...value,
        completed: value.completed.filter((run) => run.id !== id),
      }));
      setNotice(alreadyDeleted ? `Test ${id} has already been deleted.` : `Test ${id} deleted.`);
      if (alreadyDeleted) await refresh();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="testing">
      <section className="testing-controls" aria-label="Test run">
        <div>
          <strong role="status">
            {active ? `Test ${active.id} in progress` : runs ? "Ready to start" : "Loading test runs"}
          </strong>
          {active && <div className="muted">Started <TestTime value={active.started_at} /></div>}
          <p className="testing-guidance">
            Once everyone has left the camera view, wait about one minute before pressing End test.
          </p>
        </div>
        <div className="testing-actions">
          <button type="button" disabled={busy || !runs || Boolean(active)} onClick={() => refresh(SESSIONS)}>
            Start test
          </button>
          <button type="button" disabled={busy || !active} onClick={() => refresh(`${SESSIONS}/${active.id}/end`)}>
            End test
          </button>
        </div>
        {error && (
          <div className="testing-error">
            <span role="alert">{error}</span>
            <button type="button" disabled={busy} onClick={() => refresh()}>Retry loading tests</button>
          </div>
        )}
      </section>
      <section aria-labelledby="completed-tests">
        <h3 id="completed-tests">Completed tests</h3>
        {notice && <p className="testing-notice" role="status">{notice}</p>}
        {runs?.completed.length === 0 && <p className="muted">No completed tests yet.</p>}
        {runs?.completed.map((run) => (
          <CompletedTest key={run.id} run={run} busy={busy} onCount={updateCount} onDelete={removeRun} />
        ))}
      </section>
    </div>
  );
}

function TestTime({ value }) {
  return <time dateTime={value}>{fullTime(value)}</time>;
}

function CompletedTest({ run, busy, onCount, onDelete }) {
  const [open, setOpen] = useState(false);
  const [details, setDetails] = useState(null);
  const [error, setError] = useState(null);
  const [deletion, setDeletion] = useState(null);
  const path = `${SESSIONS}/${run.id}`;
  const count = run.detection_count;

  useEffect(() => {
    if (!open) return undefined;
    let current = true;
    get(path).then(
      (result) => {
        if (!current) return;
        onCount(run.id, result.session.detection_count);
        setDetails(result.events);
      },
      (failure) => { if (current) setError(failure.message); },
    );
    return () => { current = false; };
  }, [onCount, open, path, run.id]);

  function toggle(event) {
    setOpen(event.currentTarget.open);
    if (!event.currentTarget.open) {
      setDetails(null);
      setError(null);
    }
  }

  async function deleteRun() {
    setDeletion("deleting");
    try {
      await onDelete(run.id);
    } catch (failure) {
      setDeletion({ failed: failure.message });
    }
  }

  return (
    <details className="testing-run" onToggle={toggle}>
      <summary>
        <strong>Test {run.id}</strong>
        <span className="testing-run-meta muted">
          <span>Start <TestTime value={run.started_at} /></span>
          <span>End <TestTime value={run.ended_at} /></span>
          <span>{count} {count === 1 ? "detection" : "detections"}</span>
        </span>
      </summary>
      {open && (
        <>
          <div className="testing-run-actions">
            <a className="testing-download" href={`${API}${path}/export.csv`}>Download CSV</a>
            <button type="button" className="button secondary" disabled={busy} onClick={() => setDeletion("asking")}>
              {deletion === "deleting" ? "Deleting…" : "Delete test"}
            </button>
          </div>
          {deletion === "asking" && (
            <ConfirmDialog
              title={`Delete Test ${run.id}?`}
              message="This permanently removes the test session and its CSV download. Its detections and clips will still be available in Events."
              confirm="Delete test"
              onConfirm={deleteRun}
              onCancel={() => setDeletion(null)}
            />
          )}
          {deletion?.failed && (
            <p className="testing-message testing-delete-error" role="alert">
              Could not delete Test {run.id}. {deletion.failed} Select Delete test to retry.
            </p>
          )}
          {error ? <p className="testing-message" role="alert">{error}</p>
            : details === null ? <p className="testing-message" role="status">Loading detections</p>
              : details.length ? <Detections events={details} id={run.id} />
                : <p className="testing-message">No detections registered during this test.</p>}
        </>
      )}
    </details>
  );
}

function Detections({ events, id }) {
  return (
    <div className="testing-detections" tabIndex={0} role="region" aria-label={`Detections for Test ${id}`}>
      <table>
        <thead>
          <tr>
            <th scope="col">Event time</th>
            <th scope="col">Event type</th>
            <th scope="col">Camera</th>
            <th scope="col">Source</th>
            <th scope="col">Method</th>
          </tr>
        </thead>
        <tbody>
          {events.map((event) => (
            <tr key={event.event_id}>
              <td><TestTime value={event.event_time} /></td>
              <td>{eventLabel(event.event_type)}</td>
              <td>Camera {event.camera_id}</td>
              <td>{TOPICS[event.detection_topic] ?? "Unknown"}</td>
              <td>{METHODS[event.detection_method] ?? "Unknown"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
