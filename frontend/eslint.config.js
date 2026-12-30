import js from "@eslint/js";
import vue from "eslint-plugin-vue";
import globals from "globals";
import tseslint from "typescript-eslint";

// Markup written from a string: only the two files named below may.
const MARKUP_SINKS = [
  { selector: "AssignmentExpression > MemberExpression.left[property.name=/^(innerHTML|outerHTML)$/]", message: "Markup from a string: build nodes, or name the file in eslint.config.js and docs/SECURITY.md." },
  { selector: "CallExpression[callee.property.name='insertAdjacentHTML']", message: "Markup from a string: build nodes instead." },
  { selector: "CallExpression[callee.object.name='document'][callee.property.name=/^(write|writeln)$/]", message: "Markup from a string: build nodes instead." },
];

// A refusal is told by its `reason`: its words may change in any release. A message first put in a variable is not seen.
const REFUSAL_WORDS = [
  ":matches(MemberExpression[object.property.name='refusal'], MemberExpression[object.expression.property.name='refusal'])[property.name='message']",
  "CallExpression[callee.property.name=/^(test|exec)$/] MemberExpression[property.name='message']",
  "CallExpression[callee.property.name=/^(match|matchAll|search|includes|startsWith|endsWith)$/][callee.object.property.name='message']",
].map((selector) => ({ selector, message: "Tell a refusal by `refusal.reason`, and word it with src/api/problems.ts. (This rule cannot follow a message through a variable.)" }));
const SILENCE = [{ selector: "Literal[value='The server is not answering.']", message: "Import OFFLINE from src/api/problems.ts, or call its writeProblem." }];

export default tseslint.config(
  { ignores: ["node_modules/", "coverage/", ".cache/", "src/api/generated/"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...vue.configs["flat/essential"],
  {
    languageOptions: {
      globals: globals.browser,
      parserOptions: { parser: tseslint.parser },
    },
    rules: {
      // C1 and C2 of docs/CODE-STANDARDS.md.
      "max-statements": ["error", 25],
      "max-lines": ["error", { max: 250, skipBlankLines: true, skipComments: true }],
      // The coverage bar admits no exemptions.
      "no-warning-comments": [
        "error",
        { terms: ["v8 ignore", "istanbul ignore", "c8 ignore"], location: "anywhere" },
      ],
      // style-src 'self' blocks a style attribute Vue hoists into an HTML string.
      "vue/no-static-inline-styles": "error",
      // Text, never markup: agent output and parsed passages are untrusted.
      "vue/no-v-html": "error",
    },
  },
  // The page's code, less its two named sinks: Read's blocks (markdown-it with html off, every text escaped) and the
  // TeX view's KaTeX MathML. docs/SECURITY.md lists them.
  {
    files: ["src/**/*.{ts,vue}"],
    ignores: ["src/document/patch.ts", "src/document/tex.ts"],
    rules: { "no-restricted-syntax": ["error", ...MARKUP_SINKS, ...REFUSAL_WORDS, ...SILENCE] },
  },
  // Where a refusal is made and where it is worded.
  { files: ["src/api/client.ts", "src/api/problems.ts"], rules: { "no-restricted-syntax": ["error", ...MARKUP_SINKS] } },
  // The Help sheet's fragments: built from the repository's docs and checked by build/help-markdown.ts.
  { files: ["src/shell/HelpArticle.vue"], rules: { "vue/no-v-html": "off" } },
  // A paper's equation: KaTeX's MathML alone, with trust off and no style attribute.
  { files: ["src/paper/FormulaText.vue"], rules: { "vue/no-v-html": "off" } },
  // shadcn-vue's own names: Button, Card.
  { files: ["src/components/ui/**"], rules: { "vue/multi-word-component-names": "off" } },
  { files: ["*.config.{js,ts}", "e2e/**", "scripts/**", "build/**"], languageOptions: { globals: globals.node } },
);
