(() => {
  const $ = id => document.getElementById(id);
  const fields = [
    ['vibration_rms_m_s2', 'Vibration', 'm/s²', 3],
    ['sound_rms', 'Microphone level', 'RMS', 4],
    ['surface_temperature_c', 'Surface temperature', '°C', 1],
    ['ambient_temperature_c', 'Ambient temperature', '°C', 1],
    ['humidity_pct', 'Humidity', '%', 1],
    ['pressure_hpa', 'Air pressure', 'hPa', 1],
  ];
  let stages = [];
  let latest = null;
  let lastError = null;
  let unconnectedDevice = false;
  const sensors = ['imu', 'microphone', 'temperature_probe', 'environment', 'door'];
  const demo = window.ANYAPPLIANCE_LIVE === false;
  const nodes = new Map();
  const displayName = value => value.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
  const pages = [...document.querySelectorAll('.page')];

  function showPage() {
    const current = pages.find(page => '#' + page.id === location.hash) || pages[0];
    $('empty').hidden = !unconnectedDevice;
    for (const page of pages) page.hidden = unconnectedDevice || page !== current;
    for (const link of document.querySelectorAll('nav a')) {
      if (link.hash === '#' + current.id) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    }
  }
  addEventListener('hashchange', showPage);
  showPage();

  const fullscreen = $('fullscreen');
  const root = document.documentElement;
  let expanded = false;
  const nativeFullscreen = () => document.fullscreenElement || document.webkitFullscreenElement;

  function syncFullscreen() {
    const active = Boolean(nativeFullscreen()) || expanded;
    fullscreen.setAttribute('aria-pressed', String(active));
    fullscreen.querySelector('span').textContent = expanded ? 'Exit expanded view'
      : active ? 'Exit full screen' : 'Full screen';
    $('fullscreen-icon').setAttribute('d', active
      ? 'M4 9h5V4m6 0v5h5M9 20v-5H4m16 0h-5v5'
      : 'M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5');
    root.classList.toggle('expanded', expanded);
  }

  fullscreen.addEventListener('click', async () => {
    if (expanded) {
      expanded = false;
    } else if (nativeFullscreen()) {
      const exit = document.exitFullscreen || document.webkitExitFullscreen;
      await exit.call(document);
    } else {
      const enter = root.requestFullscreen || root.webkitRequestFullscreen;
      try {
        if (!enter) throw new Error('Fullscreen API unavailable');
        await enter.call(root);
      } catch {
        expanded = true;
      }
    }
    syncFullscreen();
  });
  document.addEventListener('fullscreenchange', syncFullscreen);
  document.addEventListener('webkitfullscreenchange', syncFullscreen);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && expanded) {
      expanded = false;
      syncFullscreen();
    }
  });

  for (const [key, title, unit] of fields) {
    const card = document.createElement('article');
    card.className = 'panel metric';
    const name = document.createElement('span');
    name.textContent = title;
    const value = document.createElement('strong');
    const number = document.createTextNode('—');
    const suffix = document.createElement('small');
    suffix.textContent = ' ' + unit;
    suffix.hidden = true;
    value.append(number, suffix);
    card.append(name, value);
    $('metrics').append(card);
    nodes.set(key, {number, suffix});
  }

  let saving = false;
  let connected = false;
  function labelAvailability() {
    for (const button of $('labels').children) button.disabled = saving || !connected;
  }
  function updateStages(next) {
    if (JSON.stringify(next) === JSON.stringify(stages)) return;
    stages = next;
    $('labels').replaceChildren();
    for (const stage of stages) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = stage === 'unlabeled' ? 'Clear label' : displayName(stage);
      button.dataset.label = stage;
      button.addEventListener('click', async () => {
        saving = true;
        labelAvailability();
        try {
          const label = await AnyApplianceData.setLabel(stage);
          $('saved').textContent = label === 'unlabeled' ? 'Label cleared' : displayName(label) + ' label saved';
        } catch {
          $('saved').textContent = 'Could not save the label. Try again.';
        } finally {
          saving = false;
          labelAvailability();
        }
      });
      $('labels').append(button);
    }
  }
  $('host').textContent = location.origin;

  function render(packet, error) {
    latest = packet;
    lastError = error;
    const device = $('device');
    const name = device.selectedOptions[0].textContent;
    unconnectedDevice = packet ? device.value !== (packet.appliance_type || 'washer') : device.value !== 'washer';
    $('empty-name').textContent = name;
    $('name').textContent = name;
    $('updated').hidden = unconnectedDevice;
    showPage();
    if (unconnectedDevice) {
      connected = false;
      $('link').textContent = 'Disconnected';
      $('link').classList.remove('online');
      labelAvailability();
      return;
    }
    connected = Boolean(packet);
    updateStages(packet?.labels || stages);
    const readings = packet?.readings || {};
    const sensorStatus = packet?.sensor_status || {};
    const alerts = packet?.alerts || [];
    const status = demo ? 'Demo' : connected ? 'Live' : error ? 'Offline' : 'Connecting';
    if ($('link').textContent !== status) $('link').textContent = status;
    $('link').classList.toggle('online', connected && !demo);
    $('collector').textContent = status;
    $('door').textContent = ['open', 'closed'].includes(readings.door_state)
      ? displayName(readings.door_state) : '—';
    const state = packet?.activity_state;
    const hasState = state && !['not_classified', 'unknown', 'not trained'].includes(state);
    $('state').textContent = hasState ? displayName(state) : '—';
    const hasAlerts = alerts.length > 0;
    const healthy = sensors.every(key => sensorStatus[key] === 'ok' || sensorStatus[key] === 'display_only');
    const health = !connected ? '—' : hasAlerts ? 'Alert' : healthy && hasState && packet?.anomaly_status === 'normal' ? 'Good' : 'Monitoring';
    $('health-card').dataset.tone = health.toLowerCase();
    $('health').textContent = health;
    $('symbol').textContent = health === 'Good' ? '✓' : health === 'Alert' ? '!' : '·';
    $('alerts-panel').classList.toggle('has-alerts', hasAlerts);
    $('alerts-title').textContent = connected
      ? hasAlerts ? 'Active alerts' : 'No active alerts'
      : error ? 'Collector offline' : 'Checking for alerts';
    $('alerts-description').textContent = error ? 'The dashboard will reconnect automatically.' : '';
    const messages = alerts.map(alert => typeof alert === 'string' ? alert : alert?.message || alert?.title);
    $('alert-list').replaceChildren(...messages.filter(Boolean).map(message => {
      const item = document.createElement('li');
      const source = message.split(':')[0];
      const sensorNames = {temperature_probe: 'Surface temperature probe', environment: 'Ambient sensor', imu: 'Vibration sensor', microphone: 'Microphone'};
      item.textContent = sensorNames[source] ? sensorNames[source] + ' unavailable' : message;
      return item;
    }));
    for (const [key, , , precision] of fields) {
      const {number, suffix} = nodes.get(key);
      const available = Number.isFinite(readings[key]);
      number.data = available ? readings[key].toFixed(precision) : '—';
      suffix.hidden = !available;
    }
    $('model').textContent = packet?.model_status ? displayName(packet.model_status) : '—';
    $('anomaly').textContent = packet?.anomaly_status ? displayName(packet.anomaly_status) : '—';
    $('session').textContent = packet?.session || '—';
    $('updated').textContent = connected ? 'Last reading ' + new Date(packet.timestamp).toLocaleTimeString()
      : error ? 'Waiting to reconnect' : 'Waiting for the first reading';
    for (const button of $('labels').children) {
      button.setAttribute('aria-pressed', String(button.dataset.label === packet?.manual_label));
    }
    labelAvailability();
  }

  $('device').addEventListener('change', () => {
    $('saved').textContent = '';
    render(latest, lastError);
  });

  if (demo) {
    document.querySelector('details').hidden = true;
    render({
      readings: {door_state: 'closed', vibration_rms_m_s2: 0.41, sound_rms: 0.026, surface_temperature_c: 26.2,
        ambient_temperature_c: 23.6, humidity_pct: 54.3, pressure_hpa: 978.2},
      sensor_status: {door: 'ok', imu: 'ok', microphone: 'ok', environment: 'ok', temperature_probe: 'ok'},
      classification_enabled: true, activity_state: 'wash', alerts: [], timestamp: new Date().toISOString(), session: 'Demo',
    });
  } else {
    render(null);
    AnyApplianceData.subscribe(render);

  }
})();
