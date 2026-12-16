import { describe, expect, it } from "vitest";
import type { Created } from "../api/types";
import { bookingReducer, initialBooking } from "./booking";
import type { BookingAction, BookingState } from "./booking";

const created: Created = {
  booking: {
    id: "0b8f2c3e-9a1d-4c5e-8f00-1234567890ab",
    barber_id: 2,
    service_id: 1,
    start: "2026-12-14T08:00:00Z",
    end: "2026-12-14T08:30:00Z",
    status: "active",
  },
  cancel_token: "secret",
};

function run(...actions: BookingAction[]): BookingState {
  return actions.reduce(bookingReducer, initialBooking("2026-12-14"));
}

describe("booking flow", () => {
  it("walks service, barber, time, details, done", () => {
    const state = run(
      { type: "pickService", serviceId: 1 },
      { type: "pickBarber", barberId: null },
      { type: "pickDay", day: "2026-12-15" },
      { type: "pickTime", start: "2026-12-15T08:00:00Z" },
      { type: "edit", field: "name", value: "Ali Kaya" },
      { type: "edit", field: "phone", value: "0555 111 22 33" },
      { type: "submitted", result: created },
    );
    expect(state.step).toBe("done");
    expect(state.result).toBe(created);
    expect(state.barberId).toBeNull();
  });

  it("goes back one step at a time and stops at the first", () => {
    const atDetails = run(
      { type: "pickService", serviceId: 1 },
      { type: "pickBarber", barberId: 2 },
      { type: "pickTime", start: "2026-12-14T08:00:00Z" },
    );
    const steps = [atDetails];
    for (let i = 0; i < 4; i += 1) steps.push(bookingReducer(steps.at(-1) ?? atDetails, { type: "back" }));
    expect(steps.map((s) => s.step)).toEqual(["details", "time", "barber", "service", "service"]);
  });

  it("a new day clears the picked time", () => {
    const state = run(
      { type: "pickService", serviceId: 1 },
      { type: "pickBarber", barberId: 1 },
      { type: "pickTime", start: "2026-12-14T08:00:00Z" },
      { type: "back" },
      { type: "pickDay", day: "2026-12-16" },
    );
    expect(state.start).toBeNull();
    expect(state.day).toBe("2026-12-16");
  });

  it("a taken slot returns to the time step, refreshes and keeps the details", () => {
    const before = run(
      { type: "pickService", serviceId: 1 },
      { type: "pickBarber", barberId: 1 },
      { type: "pickTime", start: "2026-12-14T08:00:00Z" },
      { type: "edit", field: "name", value: "Ali Kaya" },
      { type: "edit", field: "phone", value: "05551112233" },
    );
    const after = bookingReducer(before, { type: "conflict" });
    expect(after.step).toBe("time");
    expect(after.start).toBeNull();
    expect(after.conflict).toBe(true);
    expect(after.refresh).toBe(before.refresh + 1);
    expect([after.name, after.phone]).toEqual(["Ali Kaya", "05551112233"]);
    const again = bookingReducer(after, { type: "pickTime", start: "2026-12-14T09:00:00Z" });
    expect(again.conflict).toBe(false);
  });

  it("starting over keeps the chosen day only", () => {
    const state = run(
      { type: "pickService", serviceId: 1 },
      { type: "pickDay", day: "2026-12-16" },
      { type: "reset" },
    );
    expect(state).toEqual({ ...initialBooking("2026-12-16"), refresh: state.refresh });
  });
});

describe("review follow-ups", () => {
  it("drops the taken-slot alert when another day is picked", () => {
    const lost = bookingReducer({ ...initialBooking("2026-12-14"), step: "details" }, { type: "conflict" });
    expect(bookingReducer(lost, { type: "pickDay", day: "2026-12-15" }).conflict).toBe(false);
  });

  it("sends the customer back to pick again when the service or barber is gone, keeping the details", () => {
    const filled: BookingState = {
      ...initialBooking("2026-12-14"),
      step: "details",
      serviceId: 1,
      barberId: 2,
      start: "2026-12-14T08:00:00Z",
      name: "Ali",
      phone: "05551112233",
    };
    const gone = bookingReducer(filled, { type: "gone" });
    expect(gone).toMatchObject({ step: "service", serviceId: null, barberId: null, start: null, gone: true });
    expect(gone).toMatchObject({ name: "Ali", phone: "05551112233" });
    expect(bookingReducer(gone, { type: "pickService", serviceId: 1 }).gone).toBe(false);
  });
});
