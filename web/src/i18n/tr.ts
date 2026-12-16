export const tr = {
  "lang.switch": "Dil",
  "price.try": "{amount} ₺",
  "nav.skip": "İçeriğe geç",
  "page.notFound": "Bu sayfa bulunamadı.",
  "page.home": "Randevu sayfasına dön",
  "state.loading": "Yükleniyor",
  "state.retry": "Tekrar dene",
  "error.network": "Sunucuya ulaşılamadı. Bağlantınızı kontrol edip tekrar deneyin.",
  "error.generic": "Bir sorun oldu. Biraz sonra tekrar deneyin.",
} as const;

export type MessageKey = keyof typeof tr;
