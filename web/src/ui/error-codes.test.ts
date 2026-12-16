import { expect, it } from "vitest";
import appPy from "../../../backend/src/tirasvakti/adapters/http/app.py?raw";
import errorsPy from "../../../backend/src/tirasvakti/domain/errors.py?raw";
import { KNOWN } from "./states";

// The UI translates codes by name; a typo here silently shows the generic message.
it("only translates codes the backend really sends", () => {
  const backend = new Set([
    ...[...errorsPy.matchAll(/code = "(\w+)"/g)].map((m) => m[1]),
    ...[...appPy.matchAll(/error\(\d+, "(\w+)"/g)].map((m) => m[1]),
    "network",
  ]);
  for (const code of KNOWN) expect(backend, code).toContain(code);
});
