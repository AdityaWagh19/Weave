import * as Dialog from "@radix-ui/react-dialog";
import clsx from "clsx";
import { ArrowUpRight, BookOpen, Menu, X } from "lucide-react";
import { useState, type ReactNode } from "react";

import type { RouteInfo } from "../lib/hooks";
import { Wordmark, ClayBlob, ThreadLoop } from "./Brand";

const NAV_ITEMS = [
  { href: "#/", label: "Overview", match: (path: string) => path === "/" },
  { href: "#/studio", label: "Studio", match: (path: string) => path === "/studio" || path.startsWith("/studio/") },
  { href: "#/demo", label: "Samples", match: (path: string) => path === "/demo" || path.startsWith("/demo/") },
  { href: "#/designs", label: "Designs", match: (path: string) => path === "/designs" },
];

function GuideDialog({ trigger }: { trigger: ReactNode }) {
  return (
    <Dialog.Root>
      <Dialog.Trigger asChild>{trigger}</Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay" />
        <Dialog.Content className="dialog-content" aria-describedby="guide-description">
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
            The browser renders authoritative backend artifacts. It never validates, repairs or advances a
            design on its own — even the 3D loom animation only interpolates the last state the API or
            event stream reported.
          </Dialog.Description>
          <div className="guide-grid">
            <section className="guide-tile guide-tile--mint">
              <h3>Writing a prompt</h3>
              <p>
                Name a structure and variant, repeat, colours, yarn density and the object you are making.
                Example: “Design a scarf in 2/2 twill 8x8, colours navy and cream, 24 ends per cm, 22 picks
                per cm, 16 cm wide and 150 cm long, with a fringed finish.”
              </p>
            </section>
            <section className="guide-tile guide-tile--lavender">
              <h3>Matrix orientation</h3>
              <p>
                Rows are picks (weft), columns are ends (warp). <strong>1</strong> means warp over weft;{" "}
                <strong>0</strong> means weft over warp. Nothing is transposed for display.
              </p>
            </section>
            <section className="guide-tile guide-tile--powder">
              <h3>Matrix keys</h3>
              <p>
                Click or use arrow keys to select a cell. <kbd>+</kbd>/<kbd>−</kbd> zoom, <kbd>0</kbd> fits,{" "}
                <kbd>Shift</kbd> + arrows pan. <kbd>Ctrl</kbd>/<kbd>⌘</kbd> + wheel zooms too.
              </p>
            </section>
            <section className="guide-tile guide-tile--solar">
              <h3>Status symbols</h3>
              <p>
                ✓ complete or valid · ! warning · ? inconclusive (never a pass) · ✕ failed · ◐ limited · – not
                run. Every symbol is paired with text.
              </p>
            </section>
            <section className="guide-tile guide-tile--peach">
              <h3>Loom controls</h3>
              <p>
                Orbit with drag, zoom with wheel, pan with right-drag or two fingers. Buttons issue REST
                commands; event timing comes from the WebSocket, and reconnects resume after the last seen
                sequence number.
              </p>
            </section>
            <section className="guide-tile guide-tile--mist">
              <h3>Sample data</h3>
              <p>
                Samples are deterministic outputs generated from the local core and frozen into the bundle.
                They are clearly labelled and never presented as live backend state.
              </p>
            </section>
          </div>
          <div className="dialog-content__foot">
            <ClayBlob width={44} palette="iris" />
            <p>
              Manual DSL / DesignSpec pasting lives in the artifact inspector as an inspection-only
              fallback. Interactive draft editing is out of scope for R1.
            </p>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function AppShell({
  route,
  children,
  compact = false,
}: {
  route: RouteInfo;
  children: ReactNode;
  compact?: boolean;
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const isWorkspace = route.path.startsWith("/studio") || route.path.startsWith("/demo/");

  return (
    <div className={clsx("app-shell", compact && "app-shell--compact", isWorkspace && "app-shell--workspace")}>
      <header className="site-header">
        <div className="site-header__inner">
          <Wordmark compact={isWorkspace} />
          <nav className="site-nav" aria-label="Primary">
            {NAV_ITEMS.map((item) => {
              const active = item.match(route.path);
              return (
                <a
                  key={item.href}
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
            <a href="#/studio" className="btn btn--primary btn--sm site-header__cta">
              {route.path === "/" ? "Open the studio" : "New design"}
              <ArrowUpRight size={15} aria-hidden="true" />
            </a>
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
            {NAV_ITEMS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className={clsx("mobile-nav__link", item.match(route.path) && "is-active")}
                onClick={() => setMenuOpen(false)}
              >
                {item.label}
              </a>
            ))}
            <a href="#/studio" className="btn btn--primary" onClick={() => setMenuOpen(false)}>
              New design <ArrowUpRight size={15} aria-hidden="true" />
            </a>
          </nav>
        ) : null}
      </header>

      <main id="main" className="site-main" tabIndex={-1}>
        {children}
      </main>

      <footer className="site-footer">
        <div className="site-footer__inner">
          <div className="site-footer__brand">
            <ThreadLoop width={64} />
            <div>
              <Wordmark />
              <p>From a sentence to a verified cloth simulation.</p>
            </div>
          </div>
          <div className="site-footer__cols">
            <div>
              <p className="site-footer__head">Workspace</p>
              <a href="#/">Overview</a>
              <a href="#/studio">Live studio</a>
              <a href="#/demo">Sample gallery</a>
              <a href="#/designs">Saved designs</a>
            </div>
            <div>
              <p className="site-footer__head">Artifacts</p>
              <span>DesignSpec · DSL · IR</span>
              <span>Pattern · Validation</span>
              <span>Draft · Simulation</span>
              <span>Creative preview</span>
            </div>
            <div>
              <p className="site-footer__head">Exports</p>
              <span>.weave source</span>
              <span>JSON bundle</span>
              <span>SVG / PNG rendering</span>
            </div>
          </div>
          <div className="site-footer__legal">
            <span>WEAVE R1 · Phase 7 visualization workspace</span>
            <span>
              No accounts in R1. Sample fixtures are generated from the local deterministic core and are
              never presented as live backend state.
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}
