import * as Dialog from "@radix-ui/react-dialog";
import clsx from "clsx";
import { ArrowUpRight, BookOpen, Menu, X } from "lucide-react";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { prefersReducedMotion, type RouteInfo } from "../lib/hooks";
import { WrappedYarnBead, Wordmark } from "./Brand";

type NavKey = "how" | "studio" | "samples" | "designs" | "about";

interface NavItem {
  key: NavKey;
  href: string;
  label: string;
  active?: (path: string) => boolean;
}

const NAV_ITEMS: NavItem[] = [
  { key: "how", href: "#how-it-works", label: "How it works" },
  {
    key: "studio",
    href: "#/studio",
    label: "Studio",
    active: (path) => path === "/studio" || path.startsWith("/studio/"),
  },
  {
    key: "samples",
    href: "#/samples",
    label: "Samples",
    active: (path) => path === "/samples" || path === "/demo" || path.startsWith("/demo/"),
  },
  { key: "designs", href: "#/designs", label: "Designs", active: (path) => path === "/designs" },
  { key: "about", href: "#/about", label: "About", active: (path) => path === "/about" },
];

/* -------------------------------------------------------------------------- */
/* Guide dialog                                                                */
/* -------------------------------------------------------------------------- */

const GUIDE_TILES: Array<{ tone: string; title: string; body: ReactNode }> = [
  {
    tone: "mint",
    title: "Writing a brief",
    body: (
      <>
        Say what you are making, then add what you know: structure, repeat, colors, yarn density
        and finish. Example: “Design a scarf in 2/2 twill 8x8, colors navy and cream, 24 ends per
        cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed finish.”
      </>
    ),
  },
  {
    tone: "lavender",
    title: "Rows and columns",
    body: (
      <>
        Rows are picks (weft) and columns are ends (warp). <strong>1</strong> means the warp passes
        over the weft; <strong>0</strong> means the weft passes over. Nothing is flipped for
        display.
      </>
    ),
  },
  {
    tone: "powder",
    title: "Checks and findings",
    body: (
      <>
        Every finding has a plain message and, when it applies, the exact end and pick coordinates.
        A check that cannot be decided is shown as inconclusive and never counts as a pass.
      </>
    ),
  },
  {
    tone: "solar",
    title: "Moving the 3D loom",
    body: (
      <>
        Drag to orbit, scroll to zoom, right-drag to pan, or double-click to reset. Use the view
        buttons for front, top, side or a cloth close-up, and Spin for a slow turntable. With the
        loom focused, arrow keys orbit and plus or minus zoom.
      </>
    ),
  },
  {
    tone: "peach",
    title: "Reading the draft",
    body: (
      <>
        Threading, tie-up, treadling and the lift plan show how the pattern is grouped into shafts
        and treadles.
      </>
    ),
  },
];

function GuideDialog({ trigger }: { trigger: ReactNode }) {
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>{trigger}</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay" />
        <Dialog.Content className="dialog-content guide-dialog" aria-describedby="guide-description">
          <div className="dialog-content__head">
            <div>
              <p className="eyebrow">Guide</p>
              <Dialog.Title className="dialog-title">How to read a result</Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button type="button" className="icon-btn" aria-label="Close guide">
                <X size={18} aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <Dialog.Description id="guide-description" className="dialog-lead">
            WEAVE shows its work. It reads your brief, checks the pattern and drafts the picks. The
            workspace shows those results as they are and never quietly fixes a design for you.
          </Dialog.Description>
          <div className="guide-grid">
            {GUIDE_TILES.map((tile) => (
              <section key={tile.title} className={`guide-tile guide-tile--${tile.tone}`}>
                <h3>{tile.title}</h3>
                <p>{tile.body}</p>
              </section>
            ))}
          </div>
          <div className="dialog-content__foot">
            <WrappedYarnBead width={40} palette="iris" />
            <p>
              Briefs are read and checked automatically. Use Cloth, Draft and Details to see how
              your result was made.
            </p>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/* -------------------------------------------------------------------------- */
/* Site shell                                                                  */
/* -------------------------------------------------------------------------- */

export function AppShell({
  route,
  children,
  compact = false,
  navigate,
}: {
  route: RouteInfo;
  children: ReactNode;
  compact?: boolean;
  navigate?: (to: string, options?: { replace?: boolean }) => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const isWorkspace = route.path.startsWith("/studio") || route.path.startsWith("/demo/");
  const isStudio = route.path === "/studio" || route.path.startsWith("/studio/");

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 10);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    setMenuOpen(false);
  }, [route.path]);

  useEffect(() => {
    if (!menuOpen) return undefined;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [menuOpen]);

  const goToHowItWorks = useCallback(() => {
    setMenuOpen(false);
    const behavior: ScrollBehavior = prefersReducedMotion() ? "auto" : "smooth";
    const scroll = (): boolean => {
      const target = document.getElementById("how-it-works");
      if (!target) return false;
      target.scrollIntoView({ behavior, block: "start" });
      return true;
    };
    if (scroll()) return;
    // From any other route, go home first and wait for the section to mount.
    if (navigate) navigate("/");
    else window.location.hash = "#/";
    let attempts = 0;
    const wait = () => {
      attempts += 1;
      if (scroll() || attempts > 240) return;
      window.requestAnimationFrame(wait);
    };
    window.requestAnimationFrame(wait);
  }, [navigate]);

  const isActive = (item: NavItem) => Boolean(item.active?.(route.path));

  return (
    <div
      className={clsx(
        "app-shell",
        compact && "app-shell--compact",
        isWorkspace && "app-shell--workspace",
      )}
    >
      <header className={clsx("site-header", scrolled && "is-scrolled", menuOpen && "is-open")}>
        <div className="site-header__inner">
          <Wordmark compact={isWorkspace} />
          <nav className="site-nav" aria-label="Primary">
            {NAV_ITEMS.map((item) => {
              const active = isActive(item);
              if (item.key === "how") {
                return (
                  <a
                    key={item.key}
                    href="#/"
                    className="site-nav__link"
                    onClick={(event) => {
                      event.preventDefault();
                      goToHowItWorks();
                    }}
                  >
                    {item.label}
                  </a>
                );
              }
              return (
                <a
                  key={item.key}
                  href={item.href}
                  className={clsx("site-nav__link", active && "is-active")}
                  aria-current={active ? "page" : undefined}
                >
                  {item.label}
                </a>
              );
            })}
          </nav>
          <div className="site-header__actions">
            <GuideDialog
              trigger={
                <button type="button" className="btn btn--quiet btn--sm site-header__guide">
                  <BookOpen size={15} aria-hidden="true" />
                  Guide
                </button>
              }
            />
            {!isStudio ? (
              <a href="#/studio" className="btn btn--primary btn--sm site-header__cta">
                Open the studio
                <ArrowUpRight size={14} aria-hidden="true" />
              </a>
            ) : null}
            <button
              type="button"
              className="icon-btn site-header__menu"
              aria-label={menuOpen ? "Close navigation" : "Open navigation"}
              aria-expanded={menuOpen}
              aria-controls="mobile-nav"
              onClick={() => setMenuOpen((value) => !value)}
            >
              {menuOpen ? <X size={18} aria-hidden="true" /> : <Menu size={18} aria-hidden="true" />}
            </button>
          </div>
        </div>
        {menuOpen ? (
          <nav id="mobile-nav" className="mobile-nav" aria-label="Mobile">
            <ul className="mobile-nav__list">
              {NAV_ITEMS.map((item) => {
                const active = isActive(item);
                if (item.key === "how") {
                  return (
                    <li key={item.key}>
                      <a
                        href="#/"
                        className="mobile-nav__link"
                        onClick={(event) => {
                          event.preventDefault();
                          goToHowItWorks();
                        }}
                      >
                        {item.label}
                      </a>
                    </li>
                  );
                }
                return (
                  <li key={item.key}>
                    <a
                      href={item.href}
                      className={clsx("mobile-nav__link", active && "is-active")}
                      aria-current={active ? "page" : undefined}
                      onClick={() => setMenuOpen(false)}
                    >
                      {item.label}
                    </a>
                  </li>
                );
              })}
            </ul>
            <div className="mobile-nav__foot">
              {!isStudio ? (
                <a href="#/studio" className="btn btn--primary" onClick={() => setMenuOpen(false)}>
                  Open the studio
                  <ArrowUpRight size={15} aria-hidden="true" />
                </a>
              ) : null}
              <GuideDialog
                trigger={
                  <button type="button" className="btn btn--quiet btn--sm">
                    <BookOpen size={15} aria-hidden="true" />
                    Guide
                  </button>
                }
              />
            </div>
          </nav>
        ) : null}
      </header>

      <main id="main" className="site-main" tabIndex={-1}>
        {children}
      </main>

      <footer className="site-footer">
        <div className="site-footer__inner">
          <div className="site-footer__top">
            <div className="site-footer__brand">
              <Wordmark />
              <p>From a plain-language brief to a checked weave draft, on your own computer.</p>
            </div>
            <nav className="site-footer__nav" aria-label="Footer">
              <a href="#/studio">Studio</a>
              <a href="#/samples">Samples</a>
              <a href="#/about">About</a>
              <a href="#/designs">Designs</a>
            </nav>
          </div>
          <div className="site-footer__bottom">
            <p className="site-footer__status">
              <span className="site-footer__dot" aria-hidden="true" />
              Local build 0.1.0
            </p>
            <p className="site-footer__note">
              No accounts. Your designs stay on your computer. MIT licensed.
            </p>
            <div className="site-footer__meta">
              <GuideDialog
                trigger={
                  <button type="button" className="site-footer__guide">
                    <BookOpen size={14} aria-hidden="true" />
                    Guide
                  </button>
                }
              />
              <span>© 2026 WEAVE</span>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
