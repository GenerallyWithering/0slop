import { load } from "./good_list.js";

export function show(items) {
  consle.log(items); // BAD
  if (typeof items === "strnig") return load(items); // BAD
  return readTrips(items); // BAD
}
