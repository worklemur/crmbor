import { ru } from "date-fns/locale";
import { useEffect, useRef, useState } from "react";
import { DayPicker } from "react-day-picker";
import "react-day-picker/style.css";

type Props = {
  label: string;
  value: Date | undefined;
  onChange: (d: Date | undefined) => void;
  className?: string;
};

export function DateField({ label, value, onChange, className }: Props) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);

  return (
    <div ref={rootRef} className={`relative ${className ?? ""}`}>
      <span className="text-xs text-zinc-600">{label}</span>
      <div className="mt-0.5">
        <button
          type="button"
          className="w-full min-w-[9rem] rounded border border-zinc-200 bg-white px-2 py-1.5 text-left text-sm hover:bg-zinc-50"
          onClick={() => setOpen((o) => !o)}
        >
          {value ? value.toLocaleDateString("ru-RU") : "Выбрать дату…"}
        </button>
      </div>
      {open && (
        <div className="absolute z-50 mt-1 rounded-lg border border-zinc-200 bg-white p-2 shadow-lg">
          <DayPicker
            mode="single"
            selected={value}
            onSelect={(d) => {
              onChange(d);
              setOpen(false);
            }}
            locale={ru}
            classNames={{
              root: "rdp-root text-sm",
              day_button: "rounded-md",
              selected: "bg-stone-800 text-white rounded-md",
              today: "font-bold",
            }}
          />
        </div>
      )}
    </div>
  );
}
