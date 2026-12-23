import { useEffect, useRef } from "react";

export function MagneticButton({
  children,
  className = "",
  strength = 0.14,
  ...props
}) {
  const ref = useRef(null);

  useEffect(() => {
    const button = ref.current;
    if (!button) return;

    function onMove(event) {
      if (event.pointerType !== "mouse") return;
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

      const inner = button.querySelector(".magnetic-inner");
      if (!inner) return;

      const rect = button.getBoundingClientRect();
      const x = (event.clientX - (rect.left + rect.width / 2)) * strength;
      const y = (event.clientY - (rect.top + rect.height / 2)) * strength;
      inner.style.transform = `translate3d(${x}px, ${y}px, 0)`;
    }

    function onLeave() {
      const inner = button.querySelector(".magnetic-inner");
      if (inner) inner.style.transform = "";
    }

    button.addEventListener("pointermove", onMove);
    button.addEventListener("pointerleave", onLeave);
    return () => {
      button.removeEventListener("pointermove", onMove);
      button.removeEventListener("pointerleave", onLeave);
    };
  }, [strength]);

  return (
    <button ref={ref} className={`magnetic ${className}`.trim()} {...props}>
      <span className="magnetic-inner">{children}</span>
    </button>
  );
}