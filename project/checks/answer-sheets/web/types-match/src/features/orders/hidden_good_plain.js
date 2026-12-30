// @ts-check
import { readFile } from "node:fs/promises";

export async function load(name) {
  return JSON.parse(await readFile(name, "utf8"));
}
