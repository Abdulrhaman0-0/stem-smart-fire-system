# SmartFire Web Dashboard

Static English dashboard for the Raspberry Pi Firebase telemetry schema.

## Configure

1. Create a Firebase Web App in the same Firebase project used by the Pi.
2. Enable **Authentication → Sign-in method → Anonymous**.
3. Copy `firebase-config.example.js` to `firebase-config.js` and fill in the Web App settings from Firebase.
4. Make sure `databaseURL` and `deviceId` match the Pi's `.env`.
5. Deploy the `web/` directory using Firebase Hosting or another static host.

The real `firebase-config.js` is ignored by Git. It contains public web-app configuration, not the Admin service-account private key.

## Database rules

Review `firebase-rules.json` in the Firebase Realtime Database Rules editor. It allows authenticated reads and denies client writes. Anonymous authentication lets anyone with the dashboard URL obtain a read-only session. The Raspberry Pi Admin SDK writes telemetry using its private service account and bypasses client rules.

Do not use public unauthenticated reads or public writes.

## Data displayed

- Latest temperature, humidity, MQ-2 and Sharp estimated voltage, flame and camera state.
- Fused state and reason, AI model status, vision confidence/age and degraded-input flag.
- Latest 120 telemetry records in two trend charts.
- Latest 20 fusion state-change events.

Sharp is shown as an uncalibrated voltage proxy, not particulate concentration.


## Deploy with Firebase Hosting

Install the Firebase CLI, select the same Firebase project, then deploy this
folder:

```bash
npm install -g firebase-tools
cd web
firebase login
firebase use --add
firebase deploy --only hosting
```

Before deploying, create the local `firebase-config.js` file from the
example. It is intentionally ignored by Git and must be present in the
hosting directory at deploy time. In the Firebase console, enable Anonymous
Authentication and publish the read-only rules from `firebase-rules.json`.
