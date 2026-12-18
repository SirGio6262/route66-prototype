// Trigger engine for the in-car audio test.
// Runs inside the background location task, so it must not depend on React state.
import * as TaskManager from 'expo-task-manager';
import { createAudioPlayer, setAudioModeAsync } from 'expo-audio';
import STORIES from './stories';

export const TASK = 'route66-location';

const state = {
  fences: STORIES.map((s) => ({ ...s, played: false })), // Tulsa coordinates by default
  radiusM: 150,
  queue: [],
  playing: null,
  fixes: 0,
  lastFix: null,
  log: [],
  listeners: new Set(),
};

let player = null;

function emit() {
  state.listeners.forEach((fn) => fn());
}

export function log(msg) {
  const t = new Date().toLocaleTimeString();
  state.log.unshift(`${t}  ${msg}`);
  state.log.length = Math.min(state.log.length, 60);
  emit();
}

export function subscribe(fn) {
  state.listeners.add(fn);
  return () => state.listeners.delete(fn);
}

export function getState() {
  return state;
}

export async function configureAudio(mode) {
  // mode: 'duckOthers' lowers the user's music while a story plays;
  // 'doNotMix' pauses it. Navigation prompts are handled by the nav app and the OS.
  await setAudioModeAsync({
    playsInSilentMode: true,
    shouldPlayInBackground: true,
    interruptionMode: mode,
  });
  if (!player) {
    player = createAudioPlayer(null);
    player.addListener('playbackStatusUpdate', (st) => {
      if (st.didJustFinish) {
        log(`finished: ${state.playing?.name}`);
        state.playing = null;
        playNext();
      }
    });
  }
  log(`audio mode: ${mode}`);
}

function haversineM(a, b) {
  const R = 6371000;
  const toR = (d) => (d * Math.PI) / 180;
  const dLat = toR(b.lat - a.lat);
  const dLon = toR(b.lon - a.lon);
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toR(a.lat)) * Math.cos(toR(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

function playNext() {
  if (state.playing || !state.queue.length || !player) return;
  const f = state.queue.shift();
  state.playing = f;
  player.replace(f.audio);
  player.play();
  log(`PLAY: ${f.name} (${f.seconds}s)`);
}

export function playNow(f) {
  state.queue.unshift(f);
  if (state.playing) {
    player.pause();
    state.playing = null;
  }
  playNext();
}

export function stopAudio() {
  state.queue = [];
  state.playing = null;
  player?.pause();
  emit();
}

export function onFix(loc) {
  const here = { lat: loc.coords.latitude, lon: loc.coords.longitude };
  state.fixes += 1;
  state.lastFix = { ...here, at: loc.timestamp, speed: loc.coords.speed, acc: loc.coords.accuracy };
  // Look ahead at speed: a fence fires at radius or at 15 s of travel, whichever is larger.
  const speed = Math.max(0, loc.coords.speed || 0);
  const reach = Math.max(state.radiusM, speed * 15);
  for (const f of state.fences) {
    if (f.played) continue;
    const d = haversineM(here, f);
    if (d <= reach) {
      f.played = true;
      log(`fence hit: ${f.name} at ${Math.round(d)} m, ${Math.round(speed * 3.6)} km/h`);
      state.queue.push(f);
    }
  }
  playNext();
  emit();
}

// Pin the next unplayed story to a point, so the test works away from Tulsa.
export function pinNextStory(here) {
  const pinned = state.fences.filter((f) => f.pinned).length;
  const story = STORIES[pinned % STORIES.length];
  state.fences.push({ ...story, lat: here.lat, lon: here.lon, played: false, pinned: true, name: `${story.name} (pin ${pinned + 1})` });
  log(`pinned "${story.name}" at ${here.lat.toFixed(5)}, ${here.lon.toFixed(5)}`);
}

export function resetPlayed() {
  state.fences.forEach((f) => (f.played = false));
  log('all fences re-armed');
}

export function clearPins() {
  state.fences = state.fences.filter((f) => !f.pinned);
  log('pins cleared');
}

export function setRadius(m) {
  state.radiusM = m;
  emit();
}

// Must be defined at module top level so the OS can wake the JS runtime for it.
TaskManager.defineTask(TASK, ({ data, error }) => {
  if (error) {
    log(`location error: ${error.message}`);
    return;
  }
  const locs = data?.locations || [];
  locs.forEach(onFix);
});
