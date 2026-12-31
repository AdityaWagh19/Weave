import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { useRef, type ReactNode } from "react";

export interface BriefDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  eyebrow: string;
  title: string;
  children: ReactNode;
}

export function BriefDrawer({ open, onOpenChange, eyebrow, title, children }: BriefDrawerProps) {
  const openerRef = useRef<HTMLElement | null>(null);
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="brief-drawer__overlay" />
        <Dialog.Content
          className="brief-drawer"
          aria-describedby={undefined}
          onOpenAutoFocus={() => {
            openerRef.current =
              document.activeElement instanceof HTMLElement ? document.activeElement : null;
          }}
          onCloseAutoFocus={(event) => {
            const opener = openerRef.current;
            openerRef.current = null;
            if (opener && document.contains(opener)) {
              event.preventDefault();
              opener.focus();
            }
          }}
        >
          <header className="brief-drawer__head">
            <div className="brief-drawer__heading">
              <p className="eyebrow">{eyebrow}</p>
              <Dialog.Title className="brief-drawer__title">{title}</Dialog.Title>
            </div>
            <Dialog.Close className="icon-btn brief-drawer__close" aria-label="Close brief">
              <X size={18} aria-hidden="true" />
            </Dialog.Close>
          </header>
          <div className="brief-drawer__body">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
