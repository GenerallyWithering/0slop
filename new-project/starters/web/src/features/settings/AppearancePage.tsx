import { useState } from "react";
import { CHOICES, NORMAL, useLook, type Look } from "../../lib/look";

const NAMES: Record<keyof Look, string> = { accent: "Accent color", font: "Font", textSize: "Text size" };
const PARTS = Object.keys(NAMES) as (keyof Look)[];

export function AppearancePage() {
  const [look, changeLook] = useLook();
  const [saved, setSaved] = useState(true);
  const change = (next: Look) => setSaved(changeLook(next));

  return (
    <section aria-labelledby="appearance">
      <h2 id="appearance">Appearance</h2>
      {PARTS.map((part) => (
        <label key={part}>
          {NAMES[part]}
          <select value={look[part]} onChange={(event) => change({ ...look, [part]: event.target.value })}>
            {CHOICES[part].map((choice) => (
              <option key={choice}>{choice}</option>
            ))}
          </select>
        </label>
      ))}
      <button type="button" onClick={() => change(NORMAL)}>
        Use the normal look
      </button>
      {!saved && <p role="alert">This couldn't be saved, so it goes back when you close the page. Check if your browser blocks storage.</p>}
    </section>
  );
}
