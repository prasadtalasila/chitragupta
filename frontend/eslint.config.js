import js from "@eslint/js";
import vue from "eslint-plugin-vue";
import globals from "globals";
import tseslint from "typescript-eslint";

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
  // The Help sheet's fragments: built from the repository's docs and checked by build/help-markdown.ts.
  { files: ["src/shell/HelpArticle.vue"], rules: { "vue/no-v-html": "off" } },
  // A draft in Read: markdown-it with html off, every text escaped, and KaTeX's MathML with no style attribute.
  { files: ["src/document/MarkdownRead.vue"], rules: { "vue/no-v-html": "off" } },
  // A paper's equation: KaTeX's MathML alone, with trust off and no style attribute.
  { files: ["src/paper/FormulaText.vue"], rules: { "vue/no-v-html": "off" } },
  // shadcn-vue's own names: Button, Card.
  { files: ["src/components/ui/**"], rules: { "vue/multi-word-component-names": "off" } },
  { files: ["*.config.{js,ts}", "e2e/**", "scripts/**", "build/**"], languageOptions: { globals: globals.node } },
);
