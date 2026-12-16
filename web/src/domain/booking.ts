import type { Created } from "../api/types";

export type Step = "service" | "barber" | "time" | "details" | "done";

export interface BookingState {
  step: Step;
  serviceId: number | null;
  /** null means "Fark etmez": any free barber. */
  barberId: number | null;
  day: string;
  start: string | null;
  name: string;
  phone: string;
  /** The last try lost its slot to someone else. */
  conflict: boolean;
  /** The chosen service or barber disappeared before the booking was saved. */
  gone: boolean;
  /** Bumped to make the time step load the slots again. */
  refresh: number;
  result: Created | null;
}

export type BookingAction =
  | { type: "pickService"; serviceId: number }
  | { type: "pickBarber"; barberId: number | null }
  | { type: "pickDay"; day: string }
  | { type: "pickTime"; start: string }
  | { type: "edit"; field: "name" | "phone"; value: string }
  | { type: "back" }
  | { type: "submitted"; result: Created }
  | { type: "conflict" }
  | { type: "gone" }
  | { type: "reset" };

const PREVIOUS: Record<Step, Step> = {
  service: "service",
  barber: "service",
  time: "barber",
  details: "time",
  done: "done",
};

export function initialBooking(day: string): BookingState {
  return {
    step: "service",
    serviceId: null,
    barberId: null,
    day,
    start: null,
    name: "",
    phone: "",
    conflict: false,
    gone: false,
    refresh: 0,
    result: null,
  };
}

export function bookingReducer(state: BookingState, action: BookingAction): BookingState {
  switch (action.type) {
    case "pickService":
      return { ...state, serviceId: action.serviceId, start: null, gone: false, step: "barber" };
    case "pickBarber":
      return { ...state, barberId: action.barberId, start: null, step: "time" };
    case "pickDay":
      return { ...state, day: action.day, start: null, conflict: false };
    case "pickTime":
      return { ...state, start: action.start, conflict: false, step: "details" };
    case "edit":
      return { ...state, [action.field]: action.value };
    case "back":
      return { ...state, step: PREVIOUS[state.step] };
    case "submitted":
      return { ...state, result: action.result, step: "done" };
    case "conflict":
      return { ...state, start: null, conflict: true, refresh: state.refresh + 1, step: "time" };
    case "gone":
      return { ...state, serviceId: null, barberId: null, start: null, conflict: false, gone: true, step: "service" };
    case "reset":
      return { ...initialBooking(state.day), refresh: state.refresh };
  }
}
