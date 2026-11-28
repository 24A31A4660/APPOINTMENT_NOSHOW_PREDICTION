/* Centralized brand identity — single source of truth across frontend */

export const BRAND = {
  name: 'SlotWise',
  namePrefix: 'Slot',
  nameAccent: 'Wise',
  tagline: 'Predict. Prevent. Optimize.',
  description:
    'Calibrated appointment no-show intelligence that turns risk signals into timely, human-centered outreach.',
  methodologyName: 'CARE',
  methodologyFull: 'CARE — Calibrated Appointment Risk & Explainability',
  safetyNote: 'Risk scores support decisions. They never cancel appointments or deny care.',
  storageTokenKey: 'slotwise_token',
  storageUserKey: 'slotwise_user',
  storageRememberKey: 'slotwise_remember',
} as const;
