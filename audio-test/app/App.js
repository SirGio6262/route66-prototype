import './engine';
import { useEffect, useState } from 'react';
import { StatusBar } from 'expo-status-bar';
import { Pressable, SafeAreaView, ScrollView, StyleSheet, Text, View } from 'react-native';
import * as Location from 'expo-location';
import {
  TASK, configureAudio, getState, subscribe, pinNextStory, resetPlayed, clearPins,
  setRadius, stopAudio, playNow, log,
} from './engine';

function Btn({ label, onPress, tone }) {
  return (
    <Pressable onPress={onPress} style={[s.btn, tone === 'go' && s.go, tone === 'stop' && s.stop]}>
      <Text style={s.btnText}>{label}</Text>
    </Pressable>
  );
}

export default function App() {
  const [, force] = useState(0);
  const [running, setRunning] = useState(false);
  const [mode, setMode] = useState('duckOthers');
  useEffect(() => subscribe(() => force((n) => n + 1)), []);
  useEffect(() => {
    Location.hasStartedLocationUpdatesAsync(TASK).then(setRunning).catch(() => {});
  }, []);
  const st = getState();

  async function start() {
    const fg = await Location.requestForegroundPermissionsAsync();
    if (fg.status !== 'granted') return log('foreground location refused');
    const bg = await Location.requestBackgroundPermissionsAsync();
    if (bg.status !== 'granted') log('background location not granted: test only works with the app open');
    await configureAudio(mode);
    // Started from a button press while the app is visible, so Android allows the
    // location foreground service (Android 14+ blocks starting it from the background).
    await Location.startLocationUpdatesAsync(TASK, {
      accuracy: Location.Accuracy.BestForNavigation,
      timeInterval: 2000,
      distanceInterval: 10,
      activityType: Location.LocationActivityType.AutomotiveNavigation,
      pausesUpdatesAutomatically: false,
      showsBackgroundLocationIndicator: true,
      foregroundService: {
        notificationTitle: 'Route 66 stories',
        notificationBody: 'Listening for nearby places while you drive',
      },
    });
    setRunning(true);
    log('drive started');
  }

  async function stop() {
    await Location.stopLocationUpdatesAsync(TASK).catch(() => {});
    stopAudio();
    setRunning(false);
    log('drive stopped');
  }

  async function pinHere() {
    const loc = st.lastFix || (await Location.getCurrentPositionAsync({})).coords;
    const here = { lat: loc.lat ?? loc.latitude, lon: loc.lon ?? loc.longitude };
    pinNextStory(here);
  }

  const fix = st.lastFix;
  const pins = st.fences.filter((f) => f.pinned);
  return (
    <SafeAreaView style={s.root}>
      <StatusBar style="light" />
      <ScrollView contentContainerStyle={s.body}>
        <Text style={s.h1}>Route 66 audio test</Text>
        <Text style={s.p}>
          Start a drive here, then open Google Maps, Waze or Apple Maps and navigate. Stories play when you
          reach a fence. Tulsa fences are built in; pin your own to test anywhere.
        </Text>

        <View style={s.row}>
          {running ? <Btn label="Stop drive" tone="stop" onPress={stop} /> : <Btn label="Start drive" tone="go" onPress={start} />}
          <Btn label="Pin story here" onPress={pinHere} />
        </View>

        <Text style={s.h2}>Effect on your music when a story starts</Text>
        <View style={s.row}>
          {['duckOthers', 'doNotMix'].map((m) => (
            <Btn key={m} label={(m === mode ? '● ' : '') + (m === 'duckOthers' ? 'Lower it' : 'Pause it')}
              onPress={() => { setMode(m); if (running) configureAudio(m); }} />
          ))}
        </View>

        <Text style={s.h2}>Fence radius (at speed it grows to 15 s of travel)</Text>
        <View style={s.row}>
          {[100, 150, 300, 500].map((m) => (
            <Btn key={m} label={(m === st.radiusM ? '● ' : '') + m + ' m'} onPress={() => setRadius(m)} />
          ))}
        </View>

        <View style={s.row}>
          <Btn label="Re-arm fences" onPress={resetPlayed} />
          <Btn label="Clear pins" onPress={clearPins} />
          <Btn label="Stop audio" onPress={stopAudio} />
        </View>

        <Text style={s.h2}>Status</Text>
        <Text style={s.mono}>
          {`fixes: ${st.fixes}\n`}
          {fix ? `last: ${new Date(fix.at).toLocaleTimeString()}  ±${Math.round(fix.acc || 0)} m  ${Math.round((fix.speed || 0) * 3.6)} km/h\n` : 'no fix yet\n'}
          {`playing: ${st.playing ? st.playing.name : '-'}   queued: ${st.queue.length}\n`}
          {`pins: ${pins.length}   played: ${st.fences.filter((f) => f.played).length}/${st.fences.length}`}
        </Text>

        <Text style={s.h2}>Log</Text>
        <Text style={s.mono}>{st.log.join('\n') || '-'}</Text>

        <Text style={s.h2}>Play a story now (audio check without driving)</Text>
        {st.fences.slice(0, 27).map((f) => (
          <Pressable key={f.id} onPress={() => playNow(f)} style={s.item}>
            <Text style={s.itemText}>{f.name}  ·  {f.seconds}s</Text>
          </Pressable>
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: '#10161d' },
  body: { padding: 16, paddingBottom: 60 },
  h1: { color: '#fff', fontSize: 28, fontWeight: '800', marginTop: 12 },
  h2: { color: '#ffb400', fontSize: 15, fontWeight: '700', marginTop: 20, marginBottom: 8 },
  p: { color: '#c9d1d9', fontSize: 16, lineHeight: 22, marginTop: 8 },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 },
  btn: { backgroundColor: '#24303c', paddingVertical: 12, paddingHorizontal: 14, borderRadius: 8, minHeight: 44 },
  go: { backgroundColor: '#00a05a' },
  stop: { backgroundColor: '#e6261f' },
  btnText: { color: '#fff', fontSize: 16, fontWeight: '600' },
  mono: { color: '#c9d1d9', fontFamily: 'Courier', fontSize: 13, lineHeight: 18 },
  item: { paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: '#24303c' },
  itemText: { color: '#fff', fontSize: 15 },
});
