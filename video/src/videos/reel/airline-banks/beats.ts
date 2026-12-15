// BEATS derived directly from work/airline-banks/voice.json + storyboard.json.
// Shot boundaries = VO line starts (seconds x 30fps, rounded). Duration =
// ceil(46.1218 * 30) + 15 = 1399 frames (single source of truth for events.json).
export const FPS = 30;
export const DURATION_IN_FRAMES = 1399;

export const SHOTS = [
  { id: "s1-hook-miles-not-planes", start: 0, end: 165 },
  { id: "s2-your-card-was-the-customer", start: 165, end: 259 },
  { id: "s3-delta-8-2b", start: 259, end: 460 },
  { id: "s4-american-6-2b-your-spend", start: 460, end: 648 },
  { id: "s5-united-collateral-peak", start: 648, end: 891 },
  { id: "s6-swipe-groceries-cash", start: 891, end: 1062 },
  { id: "s7-redeem-seat-strangers", start: 1062, end: 1228 },
  { id: "s8-payoff-cta", start: 1228, end: 1399 },
] as const;

export const VO_LINES = [
  "When flying stopped, American raised 10 billion dollars against its miles — not its planes.",
  "You were never the customer they were chasing. Your card was.",
  "In 2025, American Express paid Delta 8.2 billion dollars — just for the card partnership.",
  "American took in 6.2 billion dollars in loyalty cash that same year — money your card spending helped mint.",
  "United borrowed 6.8 billion dollars with MileagePlus posted as collateral, a program valued near 22 billion dollars.",
  "You swipe for groceries at checkout. The bank buys miles wholesale. The airline gets cash today.",
  "Later, you redeem those miles for a seat beside strangers, on a plane that was flying anyway.",
  "So the plane is the storefront, and the miles are the bank. Save this before your next card signup.",
];
