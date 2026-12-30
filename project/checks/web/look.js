// Opens pages in a hidden browser and measures them against the UI rules.
//
//     node checks/web/look.js '{"pages": [{"name": "home", "url": "http://localhost:5173/", "saved": {}}]}'
//
// "saved" goes in localStorage first, so a page can be shown with things in it.
// "looks" are choices like the largest text, also for localStorage. Every page is measured with each of them.
// "pictures" is a folder. Then it only saves pictures.
// It prints a list of [name, rule, detail] as JSON.
import AxeBuilder from "@axe-core/playwright";
import { chromium } from "playwright";

const SIZES = [
  { width: 380, height: 700 },
  { width: 1440, height: 900 },
];
const AXE_RULES = {
  "color-contrast": "ui-contrast",
  "button-name": "ui-names",
  "link-name": "ui-names",
  "input-button-name": "ui-names",
  "input-image-alt": "ui-names",
  label: "ui-names",
  "select-name": "ui-names",
};
const TV = "largest text"; // On a laptop that shows its screen on a TV.
const LIMITS = { couch: 20, click: 24, text: 12, reading: 16, weight: 400, sizes: 3, line: 90, paragraph: 120 };

// This runs inside the page.
function measure([LIMITS, onTv]) {
  const found = [];
  const seen = (element) => element.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && element.getClientRects().length > 0;
  const box = (element) => element.getBoundingClientRect();
  const onlyForReaders = (element) => {
    const style = getComputedStyle(element);
    return box(element).width <= 1 || box(element).height <= 1 || style.clipPath === "inset(50%)";
  };
  const words = (element) => (element.innerText || element.value || element.getAttribute("aria-label") || "").trim().replace(/\s+/g, " ");
  const named = (element) => `<${element.localName}> "${words(element).slice(0, 40)}"`;
  const all = [...document.body.querySelectorAll("*")].filter((element) => seen(element) && !onlyForReaders(element));
  const ownText = (element) => [...element.childNodes].filter((node) => node.nodeType === Node.TEXT_NODE).map((node) => node.data).join("").trim();
  const withText = all.filter((element) => ownText(element) && !element.closest("svg"));

  const clickable = all.filter((element) => element.matches("button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [role=link], [role=tab], [role=switch], [role=checkbox]") && !element.disabled);
  for (const element of clickable) {
    const inSentence = element.localName === "a" && getComputedStyle(element).display === "inline" && ownText(element.parentElement);
    // A checkbox can also be clicked on its label.
    const areas = [element, ...(element.labels ?? [])].map(box);
    const large = areas.some((area) => area.width >= LIMITS.click && area.height >= LIMITS.click);
    if (!inSentence && !large) {
      found.push(["ui-click-size", `${named(element)} is ${Math.round(box(element).width)} by ${Math.round(box(element).height)} px. It needs at least ${LIMITS.click} each way.`]);
    }
  }

  for (const element of clickable.filter((one) => one.matches("button, a, [role=button]"))) {
    const name = [element.innerText, element.getAttribute("aria-label"), element.title, ...[...element.querySelectorAll("img, title")].map((one) => one.alt ?? one.textContent)].join("");
    // Axe already reports the ones with no name at all. A sign like × is not a name either.
    if (name.trim() && !element.hasAttribute("aria-labelledby") && !/[\p{L}\p{N}]/u.test(name)) found.push(["ui-names", `${named(element)} has no words.`]);
  }

  const main = all.filter((element) => element.matches("button[type=submit], form button:not([type]), input[type=submit], [data-main]"));
  if (main.length > 1) found.push(["ui-one-main-button", `These all stand out: ${main.map(named).join(", ")}`]);
  for (const element of main) {
    if (/^(delete|remove|erase|clear|discard|reset|uninstall)\b/i.test(words(element))) {
      found.push(["ui-one-main-button", `${named(element)} is the main button, but it destroys something.`]);
    }
  }

  const sizes = new Set();
  for (const element of withText) {
    const style = getComputedStyle(element);
    const size = parseFloat(style.fontSize);
    sizes.add(Math.round(size));
    const reading = ownText(element).length > LIMITS.paragraph;
    const smallest = reading ? LIMITS.reading : LIMITS.text;
    if (size < smallest) found.push(["ui-text-size", `${named(element)} is ${size} px. It needs at least ${smallest}.`]);
    if (onTv && size < LIMITS.couch) found.push(["ui-parents", `${named(element)} is only ${size} px. It needs ${LIMITS.couch} there.`]);
    if (Number(style.fontWeight) < LIMITS.weight) found.push(["ui-text-size", `${named(element)} uses a thin font.`]);
    const line = box(element).width / (size * 0.5);
    if (reading && line > LIMITS.line) found.push(["ui-easy-to-read", `${named(element)} has about ${Math.round(line)} characters on a line.`]);
  }
  if (sizes.size > LIMITS.sizes) found.push(["ui-easy-to-read", `The page has ${sizes.size} text sizes: ${[...sizes].sort((a, b) => a - b).join(", ")} px.`]);

  const page = document.documentElement;
  if (page.scrollWidth > page.clientWidth + 1) found.push(["ui-cut-off", `The page is wider than the window: ${page.scrollWidth} px in ${page.clientWidth}.`]);
  for (const element of all) {
    // A field scrolls when you type in it.
    if (element.matches("input, textarea, select")) continue;
    const style = getComputedStyle(element);
    const hides = (way) => ["hidden", "clip"].includes(style[way]);
    const shortened = style.textOverflow === "ellipsis" && (element.title || element.closest("[title]"));
    const wide = hides("overflowX") && element.scrollWidth > element.clientWidth + 1;
    const high = hides("overflowY") && element.scrollHeight > element.clientHeight + 1 && style.webkitLineClamp === "none";
    if ((wide || high) && words(element) && !shortened) found.push(["ui-cut-off", `The words of ${named(element)} don't fit.`]);
  }
  const parts = all.filter((element) => clickable.includes(element) || withText.includes(element));
  parts.forEach((one, number) => {
    for (const other of parts.slice(number + 1)) {
      if (one.contains(other) || other.contains(one)) continue;
      if ([one, other].some((element) => element.closest("[aria-hidden=true]") || ["fixed", "sticky"].includes(getComputedStyle(element).position))) continue;
      const [a, b] = [box(one), box(other)];
      const across = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const down = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (across > 2 && down > 2) found.push(["ui-cut-off", `${named(one)} and ${named(other)} overlap.`]);
    }
  });
  return found;
}

async function lookAt(browser, { name, url, saved }, size, colorScheme, choice) {
  const context = await browser.newContext({ viewport: size, colorScheme, reducedMotion: "reduce" });
  await context.addInitScript((items) => items.forEach((item) => localStorage.setItem(...item)), Object.entries({ ...saved, ...looks[choice] }));
  const page = await context.newPage();
  await page.goto(url, { waitUntil: "load" });
  if (pictures) {
    await page.screenshot({ path: `${pictures}/${name}-${choice === TV ? "tv" : size.width}-${colorScheme}.png`, fullPage: true });
    await context.close();
    return [];
  }
  const found = await page.evaluate(measure, [LIMITS, choice === TV && size === SIZES[1]]);
  const { violations } = await new AxeBuilder({ page }).withRules(Object.keys(AXE_RULES)).analyze();
  for (const { id, nodes } of violations) {
    for (const node of nodes) found.push([AXE_RULES[id], `${node.html.slice(0, 100)} ${node.any[0]?.message ?? ""}`]);
  }
  await context.close();
  return found.map(([rule, detail]) => ({ name, rule, detail, choice }));
}

// The same problem with other looks is one problem.
function together(found) {
  const groups = Map.groupBy(found, ({ name, rule, detail }) => JSON.stringify([name, rule, detail]));
  return [...groups].map(([key, same]) => {
    const [name, rule, detail] = JSON.parse(key);
    const choices = [...new Set(same.map((one) => one.choice))];
    return [name, rule, choices.includes("") ? detail : `${detail} Only with ${choices.join(", ")}.`];
  });
}

const { pages, looks = {}, pictures } = JSON.parse(process.argv[2]);
const SCHEMES = ["light", "dark"];
const everywhere = pages.flatMap((page) => SIZES.flatMap((size) => SCHEMES.map((scheme) => [page, size, scheme, ""])));
// Large words run out of room on a small screen first.
const extreme = pages.flatMap((page) => SCHEMES.flatMap((scheme) => Object.keys(looks).map((choice) => [page, SIZES[0], scheme, choice])));
const couch = TV in looks ? pages.flatMap((page) => SCHEMES.map((scheme) => [page, SIZES[1], scheme, TV])) : [];
const left = pictures ? [...everywhere, ...couch.filter(([, , scheme]) => scheme === "light")] : [...everywhere, ...extreme, ...couch];
const browser = await chromium.launch();
const found = [];
const workers = Array.from({ length: 4 }, async () => {
  while (left.length) found.push(...(await lookAt(browser, ...left.pop())));
});
await Promise.all(workers);
await browser.close();
console.log(JSON.stringify(together(found)));
