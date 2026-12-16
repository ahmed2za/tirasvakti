import { expect, it } from "vitest";
import { errorKey } from "./states";

it("maps API codes to messages and unknown codes to the generic one", () => {
  expect(errorKey("slot_unavailable")).toBe("time.conflict");
  expect(errorKey("daily_limit")).toBe("error.daily_limit");
  expect(errorKey("internal_error")).toBe("error.generic");
});
