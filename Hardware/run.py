#!/usr/bin/env python3
"""Real sensor collector, CSV logger and same-origin browser API. No simulated values."""
import argparse, array, csv, functools, json, math, os, pathlib, subprocess
import sys, threading, time, uuid
from collections import Counter, deque
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Common.appliances import PROFILES, profile
from Common.features import FEATURES, reading_features

FIELDS = {'temperature_probe': ('surface_temperature_c',),
          'environment': ('ambient_temperature_c', 'humidity_pct', 'pressure_hpa'),
          'imu': ('vibration_rms_m_s2', 'imu_samples'),
          'microphone': ('sound_rms', 'sound_dbfs', 'audio_clipping_pct')}
MODEL_ROOT = ROOT/'AI'/'artifacts'
SENSOR_NAMES = {
    'temperature_probe': 'Surface temperature probe',
    'environment': 'Ambient sensor',
    'imu': 'Vibration sensor',
    'microphone': 'Microphone',
    'door': 'Door sensor',
}
ACTIVE_WASHER_STAGES = {'wash', 'rinse', 'spin'}
# The recorded Spin windows peaked near 2 m/s²; require several seconds over
# this generous limit before reporting excessive vibration.
HIGH_VIBRATION_M_S2 = 3.0
ANOMALY_CONFIRM_SECONDS = 5.0

def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')

def vibration(samples):
    # Remove each axis's window mean (including static gravity), then vector RMS.
    means = [sum(v[i] for v in samples) / len(samples) for i in range(3)]
    return 9.80665 * math.sqrt(sum(sum((v[i]-means[i])**2 for i in range(3))
                                  for v in samples) / len(samples))

def sound(data):
    values = array.array('h', data)
    if sys.byteorder != 'little':
        values.byteswap()
    mean = sum(values) / len(values)
    rms = math.sqrt(sum((v-mean)**2 for v in values)/len(values))/32768
    return {'sound_rms': rms, 'sound_dbfs': 20*math.log10(max(rms, 1e-9)),
            'audio_clipping_pct': 100*sum(abs(v)>=32760 for v in values)/len(values)}

class Runtime:
    def __init__(self, output_root, appliance_type='washer'):
        self.stop = threading.Event()
        self.lock = threading.RLock()
        self.i2c_lock = threading.Lock()
        self.output_root = output_root
        self.diagnostics_root = output_root/'diagnostics'
        self.diagnostics_root.mkdir(parents=True, exist_ok=True)
        self.values = {}
        self.updated = {}
        self.errors = {k: 'Waiting for first reading' for k in FIELDS}
        profile(appliance_type)
        self.appliance_type = appliance_type
        self.label = 'unlabeled'
        self.sequence = 0
        self.latest = None
        self.audio_process = None
        self.history = deque(maxlen=5)
        self.anomaly_streak = 0
        self.basic_anomaly_since = {}
        self.last_stage = None
        self.model_bundle = None
        self.model_error = None
        self.cycle_stage = None
        self.candidate_stage = None
        self.candidate_since = None
        self.stage_updated = None
        self._open_session()
        self._load_model()

    def _open_session(self):
        session_id = f"{self.appliance_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        self.output = self.output_root/self.appliance_type/session_id
        self.output.mkdir(parents=True, exist_ok=False)
        self.session_id = session_id
        self.events_file = (self.output/'labels.csv').open('w', newline='', buffering=1)
        self.events = csv.writer(self.events_file)
        self.events.writerow(['timestamp', 'label'])
        self.events.writerow([utc(), self.label])
        self.acceleration_file = (self.output/'acceleration.csv').open('w', newline='', buffering=1)
        self.acceleration = csv.writer(self.acceleration_file)
        self.acceleration.writerow(['timestamp', 'monotonic_s', 'x_g', 'y_g', 'z_g'])
        columns = ['timestamp', 'sequence', 'session', 'label']
        columns += [field for names in FIELDS.values() for field in names]
        columns += list(FIELDS)
        columns += ['door_state', 'door']
        self.readings_file = (self.output/'readings.csv').open('w', newline='', buffering=1)
        self.readings_writer = csv.DictWriter(self.readings_file, fieldnames=columns)
        self.readings_writer.writeheader()

    def _close_session(self):
        # Flush each file before a washer/dryer switch ends this recording.
        for stream in (self.events_file, self.acceleration_file, self.readings_file):
            if not stream.closed:
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()

    def _load_model(self):
        self.cycle_stage = None
        self.candidate_stage = None
        self.candidate_since = None
        self.stage_updated = None
        artifact = MODEL_ROOT/f'{self.appliance_type}.joblib'
        self.model_bundle = None
        self.model_error = None
        if not artifact.is_file():
            return
        try:
            import joblib
            bundle = joblib.load(artifact)
            if (bundle.get('appliance_type') != self.appliance_type
                    or bundle.get('feature_names') != list(FEATURES)):
                raise ValueError('The model features do not match the live sensor readings')
            self.model_bundle = bundle
        except Exception as error:
            self.model_error = str(error)
            print(f'{self.appliance_type} model unavailable: {error}', flush=True)

    def set_appliance(self, appliance_type):
        # The browser choice controls which labels and trained bundle the Pi uses.
        profile(appliance_type)
        with self.lock:
            if appliance_type != self.appliance_type:
                self._close_session()
                self.appliance_type = appliance_type
                self.label = 'unlabeled'
                self.values.clear()
                self.updated.clear()
                self.errors = {name: 'Waiting for first reading' for name in FIELDS}
                self.history.clear()
                self.anomaly_streak = 0
                self.basic_anomaly_since.clear()
                self.last_stage = None
                self.latest = None
                self._open_session()
            self._load_model()
            return {'appliance_type': self.appliance_type,
                    'display_name': profile(self.appliance_type)['display_name'],
                    'labels': list(profile(self.appliance_type)['labels']),
                    'session': self.session_id,
                    'model_status': self.model_status()}

    def model_status(self):
        if self.model_error:
            return 'error'
        if not self.model_bundle:
            return 'not trained'
        has_classifier = self.model_bundle.get('stage_model') is not None
        has_detector = bool(self.model_bundle.get('anomaly_models'))
        if has_classifier and has_detector:
            return 'ready'
        if has_classifier:
            return 'stage model only'
        if has_detector:
            return 'anomaly model only'
        return 'not trained'

    def update(self, sensor, values):
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values.values()):
            raise ValueError('Non-finite sensor reading')
        with self.lock:
            self.values.update(values)
            self.updated[sensor] = time.monotonic()
            self.errors.pop(sensor, None)

    def fail(self, sensor, error):
        with self.lock:
            text = str(error)
            if self.errors.get(sensor) != text:
                print(f'{sensor}: {text}', flush=True)
            self.errors[sensor] = text
            self.updated.pop(sensor, None)

    def set_label(self, label):
        with self.lock:
            if label not in profile(self.appliance_type)['labels']:
                raise ValueError('Unknown label for selected appliance')
            self.events.writerow([utc(), label])
            self.events_file.flush()
            self.label = label

    def record_acceleration(self, timestamp, monotonic_s, xyz):
        with self.lock:
            self.acceleration.writerow([timestamp, monotonic_s, *xyz])

    def reed_switch(self, pin, invert=False):
        """Read a normally-open reed switch wired between a BCM GPIO and GND."""
        while not self.stop.is_set():
            try:
                from gpiozero import Button

                with Button(pin, pull_up=True, bounce_time=0.05) as switch:
                    while not self.stop.is_set():
                        closed = bool(switch.is_pressed) != invert
                        with self.lock:
                            self.values['door_state'] = 'closed' if closed else 'open'
                            self.updated['door'] = time.monotonic()
                            self.errors.pop('door', None)
                        self.stop.wait(0.1)
            except Exception as error:
                self.fail('door', error)
                self.stop.wait(3)

    def packet(self):
        with self.lock:
            return self.latest

    def track_cycle(self, prediction, now):
        """Keep confirmed washer Spin through slowdowns; require evidence to exit."""
        if self.appliance_type != 'washer':
            return prediction
        if (prediction in ('unknown', 'not trained') or
                self.stage_updated is not None and now - self.stage_updated > 5):
            self.cycle_stage = None
            self.candidate_stage = None
            self.candidate_since = None
        self.stage_updated = now
        candidate = prediction
        if self.cycle_stage == 'spin' and prediction in ('idle', 'finished'):
            candidate = 'finished'
        if candidate != self.candidate_stage:
            self.candidate_stage = candidate
            self.candidate_since = now
        elapsed = now - self.candidate_since
        if self.cycle_stage == 'spin':
            if candidate == 'finished' and elapsed >= 90:
                self.cycle_stage = 'finished'
            elif candidate in ('fill', 'rinse') and elapsed >= 20:
                self.cycle_stage = candidate
            elif candidate in ('unknown', 'not trained'):
                self.cycle_stage = None
            return self.cycle_stage or prediction
        if self.cycle_stage == 'finished':
            if candidate == 'idle':
                return 'finished'
            if candidate in ('fill', 'wash', 'rinse', 'spin') and elapsed >= 10:
                self.cycle_stage = candidate
            return self.cycle_stage
        if candidate == 'spin':
            if elapsed >= 10:
                self.cycle_stage = 'spin'
            return self.cycle_stage or 'unknown'
        self.cycle_stage = prediction
        return prediction

    def basic_anomalies(self, stage, readings, status, now):
        """Confirm simple physical warnings without changing the stage model."""
        if self.appliance_type != 'washer':
            self.basic_anomaly_since.clear()
            return []
        conditions = {
            'door': (stage in ACTIVE_WASHER_STAGES and status['door'] == 'ok'
                     and readings['door_state'] == 'open'),
            'vibration': (stage in ACTIVE_WASHER_STAGES and status['imu'] == 'ok'
                          and readings['vibration_rms_m_s2'] is not None
                          and readings['vibration_rms_m_s2'] > HIGH_VIBRATION_M_S2),
        }
        alerts = []
        for name, active in conditions.items():
            if not active:
                self.basic_anomaly_since.pop(name, None)
                continue
            since = self.basic_anomaly_since.setdefault(name, now)
            if now - since >= ANOMALY_CONFIRM_SECONDS:
                alerts.append('Door opened during the cycle' if name == 'door'
                              else 'Excessive washer vibration')
        return alerts

    def _make_packet(self):
        status, readings = {}, {}
        for sensor, fields in FIELDS.items():
            good = time.monotonic()-self.updated.get(sensor, -1e9) < 5
            status[sensor] = 'ok' if good else 'unavailable'
            readings.update({f: self.values.get(f) if good else None for f in fields})
        door_fresh = time.monotonic()-self.updated.get('door', -1e9) < 5
        readings['door_state'] = self.values.get('door_state', 'unknown') if door_fresh else 'unknown'
        status['door'] = 'ok' if door_fresh else 'unavailable'
        sample = {name: readings.get(name) for name in FEATURES}
        sample = reading_features(sample)
        if sample is None:
            self.history.clear()
        else:
            self.history.append(sample)

        stage = 'not trained'
        anomaly_status = 'not trained' if self.model_bundle is None else 'warming up'
        anomaly_score = None
        anomaly_alert = None
        stage_model = self.model_bundle.get('stage_model') if self.model_bundle else None
        if stage_model is not None and sample is not None:
            import pandas as pd
            model_input = pd.DataFrame(list(self.history), columns=self.model_bundle['feature_names'])
            predictions = stage_model.predict(model_input)
            if self.model_bundle.get('model_kind') == 'xgboost':
                stages = [self.model_bundle['stage_labels'][int(value)] for value in predictions]
            else:
                stages = [str(value) for value in predictions]
            stage = Counter(stages).most_common(1)[0][0]
        elif self.model_bundle and len(self.model_bundle.get('stage_labels', [])) == 1:
            stage = self.model_bundle['stage_labels'][0]
        has_stage_model = False
        raw_stage = stage
        stage = self.track_cycle(stage, time.monotonic())
        if self.model_bundle:
            has_stage_model = (stage_model is not None
                               or len(self.model_bundle.get('stage_labels', [])) == 1)
        if self.model_bundle and self.history and has_stage_model:
            detector = self.model_bundle.get('anomaly_models', {}).get(raw_stage)
            if detector is not None:
                detector_input = [[self.history[-1][name] for name in FEATURES]]
                anomaly_score = float(detector.decision_function(detector_input)[0])
                if raw_stage != self.last_stage:
                    self.anomaly_streak = 0
                    self.last_stage = raw_stage
                if detector.predict(detector_input)[0] < 0:
                    self.anomaly_streak += 1
                else:
                    self.anomaly_streak = 0
                anomaly_status = 'anomaly' if self.anomaly_streak >= 3 else ('suspected' if self.anomaly_streak else 'normal')
                if anomaly_status == 'anomaly':
                    anomaly_alert = f'Unusual {self.appliance_type} reading during {raw_stage}'
            else:
                anomaly_status = 'not trained for this stage'
        self.sequence += 1
        alerts = [f'{SENSOR_NAMES[name]} unavailable'
                  for name, health in status.items() if health == 'unavailable']
        if anomaly_alert:
            alerts.append(anomaly_alert)
        basic_alerts = self.basic_anomalies(stage, readings, status, time.monotonic())
        alerts.extend(basic_alerts)
        if basic_alerts and anomaly_status in ('not trained', 'not trained for this stage', 'warming up', 'normal'):
            anomaly_status = 'anomaly'
        return {'device_id': 'anyappliance_01',
                'appliance_type': self.appliance_type,
                'display_name': profile(self.appliance_type)['display_name'],
                'timestamp': utc(), 'sequence': self.sequence,
                'readings': readings, 'sensor_status': status,
                'activity_state': stage, 'raw_activity_state': raw_stage, 'manual_label': self.label,
                'anomaly_status': anomaly_status, 'anomaly_score': anomaly_score,
                'model_status': self.model_status(), 'alerts': alerts,
                'session': self.session_id,
                'labels': list(profile(self.appliance_type)['labels']),
                'classification_enabled': stage_model is not None}

    def logger(self):
        while not self.stop.is_set():
            with self.lock:
                packet = self._make_packet()
                row = {'timestamp': packet['timestamp'], 'sequence': packet['sequence'],
                       'session': packet['session'], 'label': packet['manual_label'],
                       **packet['readings'], **packet['sensor_status']}
                self.readings_writer.writerow(row)
                self.readings_file.flush()
                if packet['sequence'] % 10 == 0:
                    os.fsync(self.readings_file.fileno())
                self.latest = packet
            self.stop.wait(1)
        with self.lock:
            self._close_session()

    def bme(self, address):
        while not self.stop.is_set():
            bus = None
            try:
                import board
                from adafruit_bme280 import basic
                with self.i2c_lock:
                    bus = board.I2C()
                    sensor = basic.Adafruit_BME280_I2C(bus, address=address)
                while not self.stop.is_set():
                    with self.i2c_lock:
                        vals = {'ambient_temperature_c': sensor.temperature,
                                'humidity_pct': sensor.relative_humidity, 'pressure_hpa': sensor.pressure}
                    self.update('environment', vals)
                    self.stop.wait(2)
            except Exception as e:
                self.fail('environment', e)
                self.stop.wait(3)
            finally:
                if bus is not None:
                    bus.deinit()

    def probe(self):
        while not self.stop.is_set():
            try:
                files = sorted(pathlib.Path('/sys/bus/w1/devices').glob('28-*/w1_slave'))
                if len(files) != 1:
                    raise RuntimeError(f'Expected one DS18B20, found {len(files)}')
                lines = files[0].read_text().splitlines()
                if len(lines) < 2 or not lines[0].endswith('YES'):
                    raise RuntimeError('DS18B20 CRC failed')
                value = int(lines[1].split('t=')[1])/1000
                if value == 85 or not -55 <= value <= 125:
                    raise RuntimeError('DS18B20 invalid/startup reading')
                self.update('temperature_probe', {'surface_temperature_c': value})
            except Exception as e:
                self.fail('temperature_probe', e)
            self.stop.wait(1)

    def imu(self):
        while not self.stop.is_set():
            try:
                from sense_hat import SenseHat
                with self.i2c_lock:
                    sensor = SenseHat()
                    sensor.set_imu_config(False, False, True)
                samples, start = [], time.monotonic()
                while not self.stop.is_set():
                    tick = time.monotonic()
                    with self.i2c_lock:
                        a = sensor.get_accelerometer_raw()
                    xyz = tuple(a[k] for k in ('x','y','z'))
                    if not all(math.isfinite(v) for v in xyz):
                        raise RuntimeError('Invalid acceleration')
                    samples.append(xyz)
                    self.record_acceleration(utc(), tick, xyz)
                    if tick-start >= 1:
                        if len(samples) < 10:
                            raise RuntimeError('Too few acceleration samples')
                        self.update('imu', {'vibration_rms_m_s2': vibration(samples), 'imu_samples': len(samples)})
                        samples, start = [], tick
                    self.stop.wait(max(0, .02-(time.monotonic()-tick)))
            except Exception as e:
                self.fail('imu', e)
                self.stop.wait(3)

    def microphone(self, device):
        while not self.stop.is_set():
            p = None
            try:
                # ALSA plug converts supported hardware format to 16 kHz mono PCM.
                with (self.diagnostics_root/'microphone.log').open('a') as err:
                    p = subprocess.Popen(['arecord','-q','-D',device,'-t','raw','-f','S16_LE',
                                          '-r','16000','-c','1'], stdout=subprocess.PIPE, stderr=err)
                    self.audio_process = p
                    while not self.stop.is_set():
                        data = p.stdout.read(32000)
                        if len(data) != 32000:
                            raise RuntimeError('Audio capture stopped; check microphone.log and arecord -l')
                        self.update('microphone', sound(data))
            except Exception as e:
                self.fail('microphone', e)
                self.stop.wait(3)
            finally:
                if p is not None:
                    p.terminate()
                    try:
                        p.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        p.kill()
                    p.stdout.close()

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, runtime, **kwargs):
        self.runtime = runtime
        super().__init__(*args, directory=str(ROOT/'UI'), **kwargs)

    def log_message(self, *args):
        pass

    def reply(self, data, status=200):
        body = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split('?')[0] == '/api/readings':
            with self.runtime.lock:
                packet = self.runtime.latest
            self.reply(packet or {'error':'Waiting for collector'}, 200 if packet else 503)
        else:
            super().do_GET()

    def do_POST(self):
        if self.path not in ('/api/label', '/api/appliance'):
            self.reply({'error':'Not found'},404)
            return
        origin = self.headers.get('Origin')
        host = self.headers.get('Host', '')
        if origin and urlsplit(origin).netloc.lower() != host.lower():
            self.reply({'error':'Cross-origin request rejected'},403)
            return
        try:
            if self.headers.get_content_type() != 'application/json':
                raise ValueError('Content-Type must be application/json')
            size = int(self.headers.get('Content-Length','0'))
            if not 0 < size <= 512:
                raise ValueError('Invalid request size')
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError('Request body must be an object')
            if self.path == '/api/appliance':
                self.reply({'ok': True, **self.runtime.set_appliance(data['appliance_type'])})
            else:
                self.runtime.set_label(data['label'])
                self.reply({'ok': True, 'label': data['label'],
                            'appliance_type': self.runtime.appliance_type,
                            'session': self.runtime.session_id})
        except (ValueError, KeyError, TypeError) as e:
            self.reply({'error':str(e)},400)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--appliance', choices=sorted(PROFILES), default='washer')
    parser.add_argument('--mic', default='plughw:CARD=Device,DEV=0')
    parser.add_argument('--bme-address', type=lambda x:int(x,0), default=0x77)
    parser.add_argument('--reed-pin', type=int, default=17, help='Reed-switch BCM GPIO (default: 17)')
    parser.add_argument('--invert-door', action='store_true', help='Reverse open and closed door states')
    parser.add_argument('--host', default='0.0.0.0')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    # Prevent two copies of this package opening the same sensors/mic.
    import fcntl
    guard = (ROOT/'.collector.lock').open('w')
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit('Collector already running. Stop the other copy first.')
    runtime = Runtime(ROOT/'DataSets', args.appliance)
    server = ThreadingHTTPServer((args.host,args.port), functools.partial(Handler,runtime=runtime))
    workers = []
    for target, params in [(runtime.logger,()),(runtime.bme,(args.bme_address,)),
                           (runtime.probe,()),(runtime.imu,()),(runtime.microphone,(args.mic,)),
                           (runtime.reed_switch,(args.reed_pin,args.invert_door))]:
        t = threading.Thread(target=target,args=params,daemon=True)
        t.start(); workers.append(t)
    print(f'Open http://{args.host}:{args.port} in a browser.\n'
          f'Appliance: {runtime.appliance_type}\nSaving data: {runtime.output}\nCtrl+C stops.', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        runtime.stop.set()
        if runtime.audio_process is not None:
            runtime.audio_process.terminate()
        server.server_close()
        for t in workers:
            t.join(timeout=3)
        with runtime.lock:
            runtime._close_session()
        print('Stopped. Session files saved.',flush=True)

if __name__ == '__main__':
    main()
