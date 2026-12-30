import { useSyncExternalStore } from "react";

export type Look = { accent: string; font: string; textSize: string };

// What each choice looks like is in src/styles/theme.css.
export const CHOICES: Record<keyof Look, [string, ...string[]]> = {
  accent: ["Blue", "Purple", "Pink", "Orange", "Green", "Gray"],
  font: ["System", "Serif", "Monospace"],
  textSize: ["Normal", "Large", "Extra large"],
};
export const NORMAL: Look = { accent: CHOICES.accent[0], font: CHOICES.font[0], textSize: CHOICES.textSize[0] };

const KEY = "look";
const listeners = new Set<() => void>();
let look = read();

// A choice that no longer exists becomes the normal one.
function read(): Look {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    const pick = (part: keyof Look) => CHOICES[part].find((choice) => choice === Object(stored)[part]) ?? NORMAL[part];
    return { accent: pick("accent"), font: pick("font"), textSize: pick("textSize") };
  } catch {
    return NORMAL;
  }
}

export function showLook() {
  Object.assign(document.documentElement.dataset, look);
}

// False when it could not be saved.
export function changeLook(next: Look): boolean {
  look = next;
  showLook();
  listeners.forEach((tell) => tell());
  try {
    localStorage.setItem(KEY, JSON.stringify(next));
    return true;
  } catch {
    return false;
  }
}

function listen(tell: () => void) {
  listeners.add(tell);
  return () => listeners.delete(tell);
}

export function useLook() {
  return [useSyncExternalStore(listen, () => look), changeLook] as const;
}
