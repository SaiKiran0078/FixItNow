import { initials } from "../lib/format.js";

const HUES = [14, 28, 168, 200, 262, 332, 96, 40];
/** A coloured circle with initials. The hue comes from the name so each person keeps their colour. */
export default function Avatar({ name, size = "md" }) {
  const hue = HUES[[...name].reduce((a, c) => a + c.charCodeAt(0), 0) % HUES.length];
  return <span className={`avatar ${size}`} style={{ "--hue": hue }} aria-hidden="true">{initials(name)}</span>;
}
