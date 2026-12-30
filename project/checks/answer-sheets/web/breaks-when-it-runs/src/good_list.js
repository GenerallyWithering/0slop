/** Without any types, and that is fine here. */
export function load(name, fallback) {
  const saved = localStorage.getItem(name);
  return saved === null ? fallback : JSON.parse(saved);
}
