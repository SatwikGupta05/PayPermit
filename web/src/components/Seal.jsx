export function Seal({ text, tone = "neutral", small = false, title = "" }) {
  return (
    <span
      className={`seal seal-${tone} ${small ? "seal-small" : ""}`}
      title={title}
    >
      {text}
    </span>
  );
}