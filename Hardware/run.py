#!/usr/bin/env python3
"""Real sensor collector, CSV logger and same-origin browser API. No simulated values."""
import argparse, array, csv, functools, json, math, os, pathlib, subprocess
import sys, threading, time, uuid
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parents[1]
LABELS = ('unlabeled', 'idle', 'fill', 'wash', 'rinse', 'drain', 'spin', 'finished')
FIELDS = {'temperature_probe': ('surface_temperature_c',),
          'environment': ('ambient_temperature_c', 'humidity_pct', 'pressure_hpa'),
          'imu': ('vibration_rms_m_s2', 'imu_samples'),
          'microphone': ('sound_rms', 'sound_dbfs', 'audio_clipping_pct')}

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
    def __init__(self, output):
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.i2c_lock = threading.Lock()
        self.values = {}
        self.updated = {}
        self.errors = {k: 'Waiting for first reading' for k in FIELDS}
        self.label = 'unlabeled'
        self.sequence = 0
        self.latest = None
        self.audio_process = None
        self.output = output
        output.mkdir(parents=True, exist_ok=False)
        self.events_file = (output/'labels.csv').open('w', newline='', buffering=1)
        self.events = csv.writer(self.events_file)
        self.events.writerow(['timestamp', 'label'])
        self.events.writerow([utc(), self.label])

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
        if label not in LABELS:
            raise ValueError('Unknown label')
        with self.lock:
            self.events.writerow([utc(), label])
            self.events_file.flush()
            self.label = label

    def packet(self):
        with self.lock:
            status, readings = {}, {}
            for sensor, fields in FIELDS.items():
                good = time.monotonic()-self.updated.get(sensor, -1e9) < 5
                status[sensor] = 'ok' if good else 'unavailable'
                readings.update({f: self.values.get(f) if good else None for f in fields})
            readings['door_state'] = 'unknown'
            status['door'] = 'not_connected'
            self.sequence += 1
            return {'device_id': 'anyappliance_01', 'appliance_type': 'Washing Machine',
                    'timestamp': utc(), 'sequence': self.sequence,
                    'readings': readings, 'sensor_status': status,
                    'activity_state': 'not_classified', 'manual_label': self.label,
                    'alerts': [f'{k}: {self.errors.get(k, "stale readings")}'
                               for k,v in status.items() if v == 'unavailable'],
                    'session': self.output.name, 'classification_enabled': False}

    def logger(self):
        columns = ['timestamp','sequence','session','label'] + [f for fs in FIELDS.values() for f in fs] + list(FIELDS)
        with (self.output/'readings.csv').open('w', newline='', buffering=1) as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            while not self.stop.is_set():
                packet = self.packet()
                writer.writerow({'timestamp': packet['timestamp'], 'sequence': packet['sequence'],
                     'session': packet['session'], 'label': packet['manual_label'],
                     **{k:v for k,v in packet['readings'].items() if k != 'door_state'},
                     **{k:v for k,v in packet['sensor_status'].items() if k != 'door'}})
                f.flush()
                if packet['sequence'] % 10 == 0:
                    os.fsync(f.fileno())
                with self.lock:
                    self.latest = packet
                self.stop.wait(1)
            os.fsync(f.fileno())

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
        with (self.output/'acceleration.csv').open('w', newline='', buffering=1) as f:
            writer = csv.writer(f)
            writer.writerow(['timestamp','monotonic_s','x_g','y_g','z_g'])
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
                        writer.writerow([utc(), tick, *xyz])
                        if tick-start >= 1:
                            if len(samples) < 10:
                                raise RuntimeError('Too few acceleration samples')
                            self.update('imu', {'vibration_rms_m_s2': vibration(samples), 'imu_samples': len(samples)})
                            samples, start = [], tick
                            f.flush()
                        self.stop.wait(max(0, .02-(time.monotonic()-tick)))
                except Exception as e:
                    self.fail('imu', e)
                    self.stop.wait(3)

    def microphone(self, device):
        while not self.stop.is_set():
            p = None
            try:
                # ALSA plug converts supported hardware format to 16 kHz mono PCM.
                with (self.output/'microphone.log').open('a') as err:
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
        if self.path != '/api/label':
            self.reply({'error':'Not found'},404)
            return
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0 < size <= 512:
                raise ValueError('Invalid request size')
            data = json.loads(self.rfile.read(size))
            self.runtime.set_label(data['label'])
            self.reply({'label': data['label']})
        except (ValueError, KeyError, TypeError) as e:
            self.reply({'error':str(e)},400)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mic', default='plughw:CARD=Device,DEV=0')
    parser.add_argument('--bme-address', type=lambda x:int(x,0), default=0x77)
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
    folder = ROOT/'DataSets'/('washer_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6])
    runtime = Runtime(folder)
    server = ThreadingHTTPServer((args.host,args.port), functools.partial(Handler,runtime=runtime))
    workers = []
    for target, params in [(runtime.logger,()),(runtime.bme,(args.bme_address,)),
                           (runtime.probe,()),(runtime.imu,()),(runtime.microphone,(args.mic,))]:
        t = threading.Thread(target=target,args=params,daemon=True)
        t.start(); workers.append(t)
    print(f'Open http://{args.host}:{args.port} on the Device.\nSaving data: {folder}\nCtrl+C stops.', flush=True)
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
        runtime.events_file.close()
        print('Stopped. Session files saved.',flush=True)

if __name__ == '__main__':
    main()
