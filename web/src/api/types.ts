export interface Shop {
  name: string;
  address: string;
  phone: string;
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
