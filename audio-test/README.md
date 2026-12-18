# In-car audio test

Goal: find out whether a companion app can play a story when the car passes a place, while Google Maps, Waze or Apple Maps navigates on the same phone, over CarPlay or Android Auto.

## Contents

- `audio/stories.json` + `app/assets/stories/*.mp3`: 27 Tulsa stories (Drive-By + Context tiers) rendered with Kokoro-82M (Apache-2.0), voice `am_michael`, mono MP3 48 kbps. `audio/stories.json` holds coordinates, text and durations. 12,386 characters, 973 s of audio.
- `web/`: one-page test, no install. Plays all stories as one 18-minute track. Tests audio routing and what happens when a nav prompt speaks. It cannot test location triggers: browsers stop location in the background.
- `app/`: Expo SDK 58 test app. A location foreground service (Android) / background location (iOS) checks the distance to each fence every fix and plays the story from the background. Tulsa fences are built in; "Pin story here" places test fences anywhere.

## Build the test app

Needs Node 20+ and a free Expo account. Builds run in Expo's cloud.

Android (APK, sideload):

    cd audio-test/app
    npm install
    npx eas-cli@latest login
    npx eas-cli@latest build -p android --profile preview

Open the link it prints on the phone, install the APK, allow location "all the time" and notifications.

iPhone needs an Apple Developer Program membership ($99/year) for an installable build:

    npx eas-cli@latest device:create      # register the iPhone
    npx eas-cli@latest build -p ios --profile preview

## Test drive

1. In the app: "Pin story here" at 2 or 3 spots on a known route (for example your driveway and two corners), at least 500 m apart.
2. Tap "Start drive". Connect CarPlay or Android Auto.
3. Open Google Maps, navigate a route through the pins. Lock the screen.
4. Note for each pin: did the story start, how late (the log shows the distance at trigger), was it heard over the car speakers, and what happened when Maps spoke.
5. Repeat with Waze and Apple Maps, and once with music playing (try "Lower it" and "Pause it").

## Status

Bundles with `npx expo export`; config plugins produce the expected iOS background modes (location, audio) and Android permissions. Not yet run on a device.
