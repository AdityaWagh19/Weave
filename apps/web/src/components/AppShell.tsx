import * as Dialog from "@radix-ui/react-dialog";
import clsx from "clsx";
import { ArrowUpRight, BookOpen, Menu, X } from "lucide-react";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { prefersReducedMotion, type RouteInfo } from "../lib/hooks";
import { WrappedYarnBead, Wordmark } from "./Brand";

type NavKey = "how" | "studio" | "demo" | "samples" | "about";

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
    key: "demo",
    href: "#/demo",
    label: "Demo",
    active: (path) => path === "/demo" || path.startsWith("/demo/"),
  },
  { key: "samples", href: "#/samples", label: "Samples", active: (path) => path === "/samples" },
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
        Name the object you are making, then what you already know: structure and variant, repeat,
        colours, yarn density and finish. Example: “Design a scarf in 2/2 twill 8x8, colours navy
        and cream, 24 ends per cm, 22 picks per cm, 16 cm wide and 150 cm long, with a fringed
        finish.”
      </>
    ),
  },
  {
    tone: "lavender",
    title: "Rows and columns",
    body: (
      <>
        Rows are picks (weft) and columns are ends (warp). <strong>1</strong> means the warp passes
        over the weft; <strong>0</strong> means the weft passes over. Nothing is transposed for
        display.
      </>
    ),
  },
  {
    tone: "powder",
    title: "Checks and findings",
    body: (
      <>
        Every finding carries a rule ID, a plain-language message and the exact end and pick
        coordinates. An inconclusive check is shown as inconclusive — it never counts as a pass.
      </>
    ),
  },
  {
    tone: "solar",
    title: "Reading the loom",
    body: (
      <>
        Drag to orbit, scroll to zoom, right-drag to pan. In samples, playback scrubs a recorded
        simulation trace; in the live studio the same controls drive the local API.
      </>
    ),
  },
  {
    tone: "peach",
    title: "Samples vs. live",
    body: (
      <>
        Samples are frozen outputs from the local deterministic core, bundled with the app and
        always labelled as such. They are never presented as live backend state.
      </>
    ),
  },
  {
    tone: "mist",
    title: "Matrix keys",
    body: (
      <>
        Click a cell or use arrow keys to select it. <kbd>+</kbd> / <kbd>−</kbd> zoom, <kbd>0</kbd>{" "}
        fits, and <kbd>Shift</kbd> + arrows pan. <kbd>Ctrl</kbd>/<kbd>⌘</kbd> + wheel zooms too.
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
              <p className="eyebrow">Studio guide</p>
              <Dialog.Title className="dialog-title">Reading a WEAVE result</Dialog.Title>
            </div>
            <Dialog.Close asChild>
              <button type="button" className="icon-btn" aria-label="Close guide">
                <X size={18} aria-hidden="true" />
              </button>
            </Dialog.Close>
          </div>
          <Dialog.Description id="guide-description" className="dialog-lead">
            WEAVE shows its working. The core interprets, validates and drafts each brief; the
            browser renders those results faithfully and never repairs or advances a design on its
            own.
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
              Interactive draft editing is not part of this release. Briefs are interpreted and
              compiled by the deterministic core, and every sample run stays clearly labelled.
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
                    Studio guide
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
              <p>From a written brief to a checked cloth simulation — on your own machine.</p>
            </div>
            <nav className="site-footer__nav" aria-label="Footer">
              <a href="#/studio">Studio</a>
              <a href="#/demo">Demo</a>
              <a href="#/samples">Samples</a>
              <a href="#/about">About</a>
              <a href="#/designs">Designs</a>
            </nav>
          </div>
          <div className="site-footer__bottom">
            <p className="site-footer__status">
              <span className="site-footer__dot" aria-hidden="true" />
              Local release candidate 0.1.0
            </p>
            <p className="site-footer__note">
              No accounts. Local-first: designs stay in your own database and files. MIT licensed.
            </p>
            <div className="site-footer__meta">
              <GuideDialog
                trigger={
                  <button type="button" className="site-footer__guide">
                    <BookOpen size={14} aria-hidden="true" />
                    Studio guide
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
