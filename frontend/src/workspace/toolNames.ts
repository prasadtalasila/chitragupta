// Each renamed tool's webapp label beside the CLI command it stands for, so a button and its tooltip cannot drift apart.
export const TOOL_NAMES = {
  gate: { label: "Check citations", command: "chitragupta draft gate" },
  stamp: { label: "Stamp", command: "chitragupta draft dossier stamp" },
  references: { label: "References…", command: "chitragupta draft references" },
  tint: { label: "Contributors", command: "chitragupta review authorship" },
} as const satisfies Record<string, { label: string; command: string }>;
