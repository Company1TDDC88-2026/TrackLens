import { useEffect, useId, useRef } from "react";

// A modal question with Cancel focused first, so Enter keeps the cells; Esc
// cancels too.
export default function ConfirmDialog({ title, message, confirm, onConfirm, onCancel }) {
  const dialog = useRef(null);
  const titleId = useId();
  const messageId = useId();

  useEffect(() => {
    dialog.current.showModal();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="confirm-dialog"
      role="alertdialog"
      aria-labelledby={titleId}
      aria-describedby={messageId}
      onCancel={(e) => {
        e.preventDefault();
        onCancel();
      }}
    >
      <h3 id={titleId}>{title}</h3>
      <p id={messageId}>{message}</p>
      <div className="confirm-actions">
        <button type="button" className="button secondary" onClick={onCancel} autoFocus>
          Cancel
        </button>
        <button type="button" className="button" onClick={onConfirm}>
          {confirm}
        </button>
      </div>
    </dialog>
  );
}
