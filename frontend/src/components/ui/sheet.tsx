// A bottom sheet on phones, a centred card on wider screens. Radix Dialog brings focus, Escape
// and the overlay; written the way shadcn/ui writes its components.
import * as Dialog from "@radix-ui/react-dialog";
import type { ReactNode } from "react";

type SheetProps = {
  title: string;
  open: boolean;
  onClose: () => void;
  footer?: ReactNode;
  children: ReactNode;
};

export function Sheet({ title, open, onClose, footer, children }: SheetProps) {
  return (
    <Dialog.Root open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-[rgba(18,22,28,.32)]" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-x-0 bottom-0 z-50 mx-auto flex max-h-[85dvh] w-full max-w-[440px] flex-col rounded-t-[22px] bg-card px-4 pt-5 pb-[max(16px,env(safe-area-inset-bottom,0px))] font-sans sm:top-1/2 sm:bottom-auto sm:-translate-y-1/2 sm:rounded-card"
        >
          <div className="mb-3 flex items-center justify-between gap-3">
            <Dialog.Title className="truncate text-[17px] font-semibold">{title}</Dialog.Title>
            <Dialog.Close className="rounded-full bg-secondary px-3 py-1 text-[14px]">Close</Dialog.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
          {footer && <div className="pt-3">{footer}</div>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
