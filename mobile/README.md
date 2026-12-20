# AChat Mobile

React Native (Expo) companion for the current read-only Azure DevOps chat API.

## Run locally

Use Node.js 22.13 or newer for Expo SDK 59. From this directory:

```sh
npm install
npx expo start
```

Use the Expo Go app to scan the development QR code, or run `npm run ios` / `npm run android` with a simulator or device connected.

Open the gear menu in AChat and enter an API URL reachable from the phone. `localhost` refers to the phone itself, so use the Mac/VM's LAN address or an HTTPS Cloudflare Tunnel address. The FastAPI CORS allowlist also needs the web app origin when using the browser client.

The PAT remains in component memory and is cleared after each request. The mobile shell currently calls the existing `/api/chat` endpoint; it does not add a separate account, password reset, marketplace, or admin service.

Expo SDK 59 is the current Expo release line at this workspace date; SDK 59 targets React Native 0.89. Keep Expo package versions aligned with `npx expo install --check` when upgrading.
