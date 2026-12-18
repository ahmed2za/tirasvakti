export interface Shop {
  name: string;
  address: string;
  phone: string;
  demo: boolean;
}

export interface Service {
  id: number;
  name_tr: string;
  name_en: string;
  duration_min: number;
  price_try: number;
}

export interface Barber {
  id: number;
  name: string;
}

export interface Availability {
  date: string;
  starts: string[];
}

export interface PublicBooking {
  id: string;
  barber_id: number;
  service_id: number | null;
  start: string;
  end: string;
  status: "active" | "cancelled";
}

export interface Created {
  booking: PublicBooking;
  cancel_token: string;
}

export interface AdminBarber extends Barber {
  is_active: boolean;
  position: number;
}

export interface AdminService extends Service {
  is_active: boolean;
  position: number;
}

export interface AdminBooking {
  id: string;
  barber_id: number;
  service_id: number | null;
  kind: "customer" | "block";
  status: "active" | "cancelled";
  source: "web" | "owner";
  start: string;
  end: string;
  customer_name: string | null;
  customer_phone: string | null;
  note: string | null;
}

export interface ClosedDay {
  day: string;
  note: string | null;
}

export interface DayHours {
  weekday: number;
  opens_at: string;
  closes_at: string;
}

export interface Clash {
  id: string;
  barber_id: number;
  start: string;
  end: string;
}
