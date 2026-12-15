import { BEATS } from '../video/src/compositions/AdComposition'

// This script exports events.json from the BEATS constant
// Run with: npx tsx scripts/export-events.ts > events.json

function generateEventsJson() {
  const events = Object.entries(BEATS).map(([name, b]) => ({
    name,
    t: b.start / 30,  // seconds at 30fps
  }))
  events.push({ name: 'end', t: BEATS.brand.end / 30 })
  return events
}

console.log(JSON.stringify(generateEventsJson(), null, 2))
