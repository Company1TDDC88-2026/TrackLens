export default function Navbar({ activePage, pages, unseen }) {
  return (
    <nav className="navbar" aria-label="Main navigation">
      {Object.entries(pages).map(([page, { label, href }]) => (
        <a
          key={page}
          href={href}
          className={activePage === page ? "tab active" : "tab"}
          aria-current={activePage === page ? "page" : undefined}
        >
          {label}
          {page === "events" && unseen > 0 && (
            <span key={unseen} className="badge">
              {unseen}
            </span>
          )}
        </a>
      ))}
    </nav>
  );
}
