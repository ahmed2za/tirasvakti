import { expect, it } from "vitest";
import { errorKey } from "./states";

it("maps API codes to messages and unknown codes to the generic one", () => {
  expect(errorKey("slot_unavailable")).toBe("time.conflict");
  expect(errorKey("daily_limit")).toBe("error.daily_limit");
  expect(errorKey("internal_error")).toBe("error.generic");
});

it("keeps the general invalid-input message free of fields the screen may not have", async () => {
  const { en } = await import("../i18n/en");
  expect(en[errorKey("invalid_input")]).not.toMatch(/name|phone/i);
});
