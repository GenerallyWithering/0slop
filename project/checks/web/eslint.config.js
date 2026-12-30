// The rules for web apps. Each message starts with the name of the rule in checks/rules.toml.
import { readFileSync } from "node:fs";
import globals from "globals";
import tseslint from "typescript-eslint";

const patterns = JSON.parse(readFileSync(new URL("../history-comments.json", import.meta.url), "utf8"));
const history = [
  ...patterns.any_case.map((one) => new RegExp(one, "i")),
  ...patterns.exact_case.map((one) => new RegExp(one)),
];
const switchOff = /^[\s*]*(eslint-(disable|enable)|eslint\s|@ts-(ignore|expect-error|nocheck)|biome-ignore|oxlint-disable|deno-lint-ignore|tslint:|(v8|c8|istanbul) ignore)/;

const comments = {
  create: (context) => ({
    Program() {
      for (const comment of context.sourceCode.getAllComments()) {
        comment.value.split("\n").forEach((line, number) => {
          const loc = { line: comment.loc.start.line + number, column: 0 };
          if (switchOff.test(line)) context.report({ loc, message: "no-switch-off-comments" });
          const text = line.replace(/^\s*\*/, "");
          if (history.some((one) => one.test(text))) context.report({ loc, message: "no-history-comments" });
        });
      }
    },
  }),
};

const EFFECT = "/^use(Layout|Insertion)?Effect$/";
const TIMER = "/^(setTimeout|setInterval|requestAnimationFrame|requestIdleCallback)$/";
const TEST = "/^(it|test|describe|suite|bench)$/";
const SWITCHED_OFF = "/^(skip|only|todo|skipIf|runIf|fixme|fail|fails|failing)$/";
const COLOR = "/^\\s*(#[0-9a-f]{3,8}|(rgb|hsl|hwb|lab|lch|oklab|oklch|color)a?\\(.*|(?!none|inherit|transparent|currentcolor|initial|unset|auto|var)[a-z]{3,})\\s*$/i";
const COLORED = "/^(color|background|backgroundColor|borderColor|outlineColor|fill|stroke|caretColor|accentColor|stopColor|stop-color)$/";
const SIZED = "/^(font|fontSize|fontFamily|padding|margin|gap|rowGap|columnGap|borderRadius|(padding|margin)(Top|Bottom|Left|Right|Inline|Block|InlineStart|InlineEnd|BlockStart|BlockEnd))$/";
const HARD_CLASS = "/-\\[(#|(rgb|hsl|oklch)a?\\()|(^|\\s|:)-?((p|m)[xytblrse]?|gap(-[xy])?|space-[xy]|text|leading|rounded[a-z-]*)-\\[\\d*\\.?\\d+(px|rem|em)\\]/";
const STYLE = ':matches(JSXAttribute[name.name="style"], VariableDeclarator[id.typeAnnotation.typeAnnotation.typeName.name="CSSProperties"])';
const VALUE = ":matches(Property, ConditionalExpression) > Literal";
const CLASSES = ":matches(JSXAttribute[name.name=/^class(Name)?$/], CallExpression[callee.name=/^(cn|clsx|cva|cx|twMerge|classNames)$/])";

const effects = [
  `CallExpression[callee.name=${EFFECT}]`,
  `CallExpression[callee.property.name=${EFFECT}]`,
  `ImportSpecifier[imported.name=${EFFECT}]:not([local.name=${EFFECT}])`,
].map((selector) => ({ selector, message: "no-use-effect" }));

const timers = [
  `CallExpression[callee.name=${TIMER}]`,
  `CallExpression[callee.object.name=/^(window|globalThis|self)$/][callee.property.name=${TIMER}]`,
  "CallExpression[callee.property.name='waitForTimeout']",
  "CallExpression[callee.object.name='cy'][callee.property.name='wait'][arguments.0.type='Literal'][arguments.0.raw=/^[0-9]/]",
].map((selector) => ({ selector, message: "no-timer-fix" }));

const skippedTests = [
  `MemberExpression[object.name=${TEST}][property.name=${SWITCHED_OFF}]`,
  `MemberExpression[object.object.name=${TEST}][property.name=${SWITCHED_OFF}]`,
  "CallExpression[callee.name=/^(xit|xtest|xdescribe|fit|fdescribe)$/]",
].map((selector) => ({ selector, message: "no-skipped-tests" }));

const styles = [
  `${STYLE} Property[key.name=${COLORED}] ${VALUE}[value=${COLOR}]`,
  `${STYLE} Property[key.name=${COLORED}] > Literal[value=${COLOR}]`,
  `${STYLE} Property[key.name=${SIZED}] > Literal[raw=/[1-9]/]`,
  `${STYLE} Property[key.name="fontFamily"] > Literal`,
  `JSXAttribute[name.name=${COLORED}] > Literal[value=${COLOR}]`,
  `${CLASSES} Literal[value=${HARD_CLASS}]`,
  `${CLASSES} TemplateElement[value.raw=${HARD_CLASS}]`,
  // Without React, code changes the style of an element by itself.
  `AssignmentExpression[left.object.property.name="style"][left.property.name=${COLORED}] > Literal[value=${COLOR}]`,
  `AssignmentExpression[left.object.property.name="style"][left.property.name=${SIZED}] > Literal[value=/[1-9][0-9.]*(px|rem|em)/]`,
  `CallExpression[callee.object.property.name="style"][callee.property.name="setProperty"] > Literal[value=${COLOR}]`,
].map((selector) => ({ selector, message: "style-file-only" }));

const ignoredErrors = [
  "CatchClause > BlockStatement[body.length=0]",
  // "void" in front says that nobody needs the answer.
  ":not(UnaryExpression[operator='void'], ChainExpression) > CallExpression[callee.property.name='catch'] > ArrowFunctionExpression > BlockStatement[body.length=0]",
  ":not(UnaryExpression[operator='void']) > ChainExpression > CallExpression[callee.property.name='catch'] > ArrowFunctionExpression > BlockStatement[body.length=0]",
].map((selector) => ({ selector, message: "no-ignored-errors" }));

const everywhere = [...skippedTests, ...ignoredErrors];
const only = (files, rules, ignores = []) => ({ files, ignores, rules: { "no-restricted-syntax": ["error", ...rules] } });
const CODE = ["**/*.{ts,tsx,js,jsx,mjs,cjs}"];
const PLAIN = ["**/*.{js,jsx,mjs,cjs}"];
// Every name that a browser, Node or a test tool gives to code. One that is in none of them is a mistake.
const known = Object.assign({}, ...Object.values(globals).map((names) => Object.fromEntries(Object.keys(names).map((name) => [name, "writable"]))));
// TypeScript finds these by itself. In plain JavaScript they only show when the app breaks. None of them asks for a type.
const breaks = [
  "constructor-super", "getter-return", "no-class-assign", "no-compare-neg-zero", "no-const-assign", "no-dupe-class-members", "no-dupe-else-if",
  "no-dupe-keys", "no-duplicate-case", "no-func-assign", "no-import-assign", "no-invalid-regexp", "no-new-native-nonconstructor", "no-obj-calls",
  "no-self-assign", "no-self-compare", "no-setter-return", "no-this-before-super", "no-undef", "no-unreachable", "no-unsafe-finally",
  "no-unsafe-negation", "no-unsafe-optional-chaining", "use-isnan", "valid-typeof",
];
const SHARED = ["src/lib/**"];
const HOOKS = ["src/hooks/**"];
const STYLE_FILES = ["src/styles/**"];

export default [
  {
    files: CODE,
    languageOptions: { parser: tseslint.parser, parserOptions: { ecmaFeatures: { jsx: true } } },
    plugins: { kit: { rules: { comments } }, "@typescript-eslint": tseslint.plugin },
    rules: { "kit/comments": "error" },
  },
  { files: ["**/*.{ts,tsx}"], rules: { "@typescript-eslint/no-explicit-any": "error" } },
  { files: PLAIN, languageOptions: { globals: known }, rules: Object.fromEntries(breaks.map((rule) => [rule, "error"])) },
  // Later entries replace earlier ones, so each place lists everything it forbids.
  only(CODE, [...everywhere, ...timers, ...effects, ...styles]),
  only(HOOKS, [...everywhere, ...timers, ...styles]),
  only(SHARED, [...everywhere, ...styles]),
  only(STYLE_FILES, everywhere),
];
