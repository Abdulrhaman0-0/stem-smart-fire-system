# SmartFire Web Dashboard

Public read-only educational demo, no sign-in. Public web SDK configuration is tracked in firebase-public-config.js; never place Admin credentials in web/.

## Deploy

On a computer with supported Node.js/npm and a Google account with Firebase Hosting and database rules deployment permissions, from the repository root:

```bash
cd web
npx --yes firebase-tools login
npx --yes firebase-tools deploy --only database,hosting --project stem-smart-fire-system
```

Deployment replaces database rules, not telemetry. Only this device's latest row and bounded history/event queries (120/20) are publicly readable. Client writes and other paths are denied; Admin SDK writes are unaffected. Public reads can consume quota. Keep confidential data out of public telemetry.

The dashboard flags telemetry older than 15 seconds as stale, a display heuristic rather than a certified heartbeat. Local alerts are independent. Sharp and MQ-2 voltages are uncalibrated proxies.
