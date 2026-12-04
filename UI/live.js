// Live sensor view and browser-to-Pi appliance/model selection.
(() => {
  if (window.ANYAPPLIANCE_LIVE !== true) return;
  document.documentElement.classList.add('live-mode');

  const metrics = [...document.querySelectorAll('.overview-grid .metric-value')];
  const rows = [...document.querySelectorAll('#page-sensors .sensor-row')];
  const connection = [...document.querySelectorAll('#page-connection .connection-card dd')];
  const chart = $('.chart-placeholder');
  const applianceButton = $('#open-selector');
  let history = [];
  let lastSequence = null;
  let currentAppliance = 'washer';
  let activeLabels = [];

  const fmt = (value, digits=2) => Number.isFinite(value) ? value.toFixed(digits) : '—';
  const apiName = {'Washing Machine': 'washer', 'Dryer': 'dryer'};
  const displayName = {washer: 'Washing Machine', dryer: 'Dryer'};
  applianceButton.disabled = false;
  $('.summary-note').textContent = 'Live sensor data · AI model status loading';
  $('#page-connection .network-card h2').textContent = 'Live appliance readings';
  $('#page-connection .network-card p').textContent = 'Sensors → Pi model → Dashboard';
  $('#page-connection .network-card small').textContent = 'The Pi collects and records sensor data while its service is running.';
  $('#page-connection .connection-card > p').textContent = 'Live updates approximately once per second.';
  chart.style.cssText = 'position:relative;display:block;min-height:60px;';

  const controls = document.createElement('section');
  controls.className = 'capture-controls';
  controls.innerHTML = `<strong>Label the observed appliance stage</strong>
    <p>Stage labels train the models; they are separate from the AI prediction.</p>
    <div class="stage-buttons"></div><p id="capture-label">Current label: unlabeled</p>
    <small id="capture-session"></small>`;
  main.append(controls);

  function setLabels(labels) {
    if (JSON.stringify(labels) === JSON.stringify(activeLabels)) return;
    activeLabels = [...labels];
    const buttons = controls.querySelector('.stage-buttons');
    buttons.replaceChildren();
    for (const label of labels) {
      const button = document.createElement('button');
      button.textContent = label;
      button.dataset.label = label;
      button.addEventListener('click', async () => {
        try {
          const response = await fetch('/api/label', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({label}),
            signal: AbortSignal.timeout(3000)
          });
          if (!response.ok) throw new Error('Could not save label');
          $('#capture-label').textContent = `Label saved: ${label}`;
        } catch (error) {
          $('#capture-label').textContent = 'Label not saved: Pi unavailable';
        }
      });
      buttons.append(button);
    }
  }

  window.addEventListener('appliance-selection-requested', async (event) => {
    const name = event.detail.name;
    const applianceType = apiName[name];
    if (!applianceType) return;
    applianceButton.disabled = true;
    $('.appliance-status').textContent = `Switching Pi to ${name}…`;
    try {
      const response = await fetch('/api/appliance', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({appliance_type: applianceType}),
        signal: AbortSignal.timeout(5000)
      });
      const config = await response.json();
      if (!response.ok) throw new Error(config.error || 'Pi rejected appliance selection');
      currentAppliance = config.appliance_type;
      window.applySelectedAppliance(displayName[currentAppliance]);
      setLabels(config.labels);
      history = [];
      lastSequence = null;
      $('#capture-session').textContent = `Saving: DataSets/${currentAppliance}/${config.session}/readings.csv`;
      $('.summary-note').textContent = `Selected ${config.display_name} · model ${config.model_status}`;
      $('.appliance-status').textContent = `${config.display_name} · ${config.model_status}`;
    } catch (error) {
      $('.appliance-status').textContent = 'Could not change appliance on the Pi';
      $('#page-alerts p').textContent = error.message;
    } finally {
      applianceButton.disabled = false;
    }
  });

  function trend() {
    const now = Date.now();
    history = history.filter(point => now - point.time <= 60000);
    if (!history.length) {
      chart.textContent = 'Waiting for vibration readings';
      return;
    }
    const ceiling = Math.max(0.1, ...history.map(point => point.value)) * 1.2;
    const points = history.map(point =>
      `${(8 + (1 - (now - point.time) / 60000) * 584).toFixed(1)},${(72 - point.value / ceiling * 64).toFixed(1)}`
    ).join(' ');
    $('.card-heading > span').textContent = `Last 60 seconds · scale 0–${ceiling.toFixed(2)} m/s²`;
    chart.innerHTML = `<svg viewBox="0 0 600 80" preserveAspectRatio="none" role="img" aria-label="Live vibration trend" style="position:absolute;inset:0;width:100%;height:100%"><path d="M8 20H592 M8 40H592 M8 60H592" fill="none" stroke="#ddd"/><polyline points="${points}" fill="none" stroke="#53535e" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
  }

  function offline() {
    $('.connection-label').textContent = 'Disconnected · no fresh readings';
    metrics.forEach(element => { element.textContent = '—'; });
    rows.forEach(row => {
      row.querySelector('strong').textContent = '—';
      row.querySelector('.health-label').textContent = 'Unavailable';
    });
    $('.appliance-status').textContent = 'No live connection';
    $('.summary-card h2').textContent = 'Waiting for the collector';
    $('.summary-card p').textContent = 'Start Hardware/run.py on the Pi. Readings are not simulated.';
    connection[0].textContent = 'Disconnected';
    $('#page-alerts h2').textContent = 'Live status unavailable';
    $('#page-alerts p').textContent = 'The backend is not supplying fresh readings.';
    $('#page-alerts .health-label').textContent = 'Disconnected';
    history = [];
    trend();
  }

  function render(packet) {
    if (JSON.stringify(packet.labels) !== JSON.stringify(activeLabels)) {
      setLabels(packet.labels);
    }
    const readings = packet.readings;
    const health = packet.sensor_status;
    $('.connection-label').textContent = 'Connected · live sensor data';
    metrics[0].textContent = `${fmt(readings.surface_temperature_c, 1)} °C`;
    metrics[1].textContent = `${fmt(readings.humidity_pct, 1)} %`;
    metrics[2].textContent = `${fmt(readings.vibration_rms_m_s2, 3)} m/s²`;
    metrics[3].textContent = fmt(readings.sound_rms, 4);
    const values = [
      `${fmt(readings.surface_temperature_c, 1)} °C`,
      `${fmt(readings.ambient_temperature_c, 1)} °C / ${fmt(readings.humidity_pct, 1)} % / ${fmt(readings.pressure_hpa, 1)} hPa`,
      `${fmt(readings.vibration_rms_m_s2, 3)} m/s²`,
      `${fmt(readings.sound_rms, 4)} RMS`,
      readings.door_state || 'Unknown'
    ];
    const sensors = ['temperature_probe', 'environment', 'imu', 'microphone', 'door'];
    rows.forEach((row, index) => {
      row.querySelector('strong').textContent = values[index];
      row.querySelector('.health-label').textContent = health[sensors[index]].replaceAll('_', ' ');
    });
    $('.appliance-status').textContent = `${packet.display_name} · ${packet.activity_state}`;
    $('.summary-card h2').textContent = packet.alerts.length ? 'Check sensor status' : 'Sensor readings are updating';
    $('.summary-card p').textContent = packet.alerts.length
      ? packet.alerts.join(' | ')
      : `${packet.model_status}; anomaly status: ${packet.anomaly_status}. Door is shown on the dashboard only.`;
    $('.summary-note').textContent = `AI ${packet.model_status} · ${packet.anomaly_status}`;
    $('#page-alerts h2').textContent = packet.alerts.length ? 'Anomaly or sensor alert' : 'No active alerts';
    $('#page-alerts p').textContent = packet.alerts.length
      ? packet.alerts.join(' | ')
      : `Stage: ${packet.activity_state}; anomaly detector: ${packet.anomaly_status}.`;
    $('#page-alerts .health-label').textContent = packet.anomaly_status;
    connection[0].textContent = 'Connected';
    connection[1].textContent = `#${packet.sequence} · ${new Date(packet.timestamp).toLocaleTimeString()}`;
    $('#capture-label').textContent = `Current label: ${packet.manual_label} · manual observation`;
    $('#capture-session').textContent = `Saving: DataSets/${packet.appliance_type}/${packet.session}/readings.csv`;
    controls.querySelectorAll('button').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.label === packet.manual_label));
    });
    if (packet.sequence !== lastSequence || packet.appliance_type !== currentAppliance) {
      if (Number.isFinite(readings.vibration_rms_m_s2)) history.push({time: Date.now(), value: readings.vibration_rms_m_s2});
      else history = [];
      lastSequence = packet.sequence;
      currentAppliance = packet.appliance_type;
    }
    trend();
  }

  async function selectInitialAppliance() {
    try {
      const response = await fetch('/api/readings', {cache: 'no-store', signal: AbortSignal.timeout(3000)});
      if (response.ok) {
        const packet = await response.json();
        currentAppliance = packet.appliance_type;
        window.applySelectedAppliance(displayName[currentAppliance]);
        setLabels(packet.labels);
      }
    } catch (error) {
      setLabels(['unlabeled', 'idle']);
    }
  }

  let lastChanged = 0;
  let sequence = null;
  async function poll() {
    try {
      const response = await fetch('/api/readings', {cache: 'no-store', signal: AbortSignal.timeout(3000)});
      if (!response.ok) throw new Error('Backend unavailable');
      const packet = await response.json();
      if (sequence !== packet.sequence || packet.appliance_type !== currentAppliance) {
        sequence = packet.sequence;
        lastChanged = Date.now();
      }
      if (Date.now() - lastChanged > 5000) throw new Error('Collector stalled');
      render(packet);
    } catch (error) {
      offline();
    }
    setTimeout(poll, 1000);
  }

  offline();
  selectInitialAppliance();
  poll();
})();
