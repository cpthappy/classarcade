// Windows: Git Bash kann process.cwd() mit kleinem Laufwerksbuchstaben liefern
// (c:\... statt C:\...). Vitest/Vite verwechselt dann Pfade und findet die
// aktuelle Suite nicht. Deshalb normalisieren wir den Laufwerksbuchstaben und
// starten Vitest im Kindprozess mit dem sauberen Pfad.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

function normalizeDrive(value) {
  return value.replace(/^[a-z]:/, (drive) => drive.toUpperCase());
}

const cwd = normalizeDrive(process.cwd());
// Auch der Pfad zum Einstiegspunkt muss normalisiert sein: import.meta.url
// trägt bei kleinem Laufwerksbuchstaben sonst die falsche Schreibweise in die
// Vite Konfiguration.
const vitestBin = normalizeDrive(
  fileURLToPath(new URL("../node_modules/vitest/vitest.mjs", import.meta.url)),
);

const result = spawnSync(process.execPath, [vitestBin, ...process.argv.slice(2)], {
  cwd,
  stdio: "inherit",
  env: {
    ...process.env,
    PWD: cwd.replaceAll("\\", "/"),
  },
});

if (result.error) {
  console.error(result.error);
  process.exit(1);
}

process.exit(result.status ?? 1);
